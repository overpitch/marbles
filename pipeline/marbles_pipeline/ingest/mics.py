"""UNICEF MICS6 files (SPSS) → harmonized births.

Expects a survey folder such as ``data/restricted/mics/NG2021MICS/`` with the MICS6 SPSS files
``bh.sav`` (birth history), ``wm.sav`` (women) and optionally ``hh.sav``, or the zip they come
in. Earlier rounds (MICS3–5) name variables differently and are refused until mapped.

MICS education levels are country-specific (``welevel``), so they are harmonized by their
value labels; an unrecognized label stops the read rather than guessing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import polars as pl

from .files import locate, read_stat
from .schema import BIRTHS, cmc_month, cmc_year, conform, normalize_weights

WM_COLUMNS = [
    "HH1", "HH2", "LN", "HH6", "HH7", "wmweight", "stratum", "PSU", "WDOI", "WDOB",
    "welevel", "windex5", "wscore",
]  # fmt: skip
BH_COLUMNS = ["HH1", "HH2", "LN", "BHLN", "BH3", "BH4C", "BH5", "BH9C"]

_SKIP = re.compile(
    r"missing|don'?t know|\bdk\b|no response|not stated|\bnsp\b|manquant|ignorad|\bns\b", re.I
)
# Checked before anything else: ISCED 4, post-secondary but not tertiary, is secondary here.
_NON_TERTIARY = re.compile(r"non[- ]tertiary", re.I)
_LEVELS: list[tuple[str, re.Pattern[str]]] = [
    ("none", re.compile(r"\bnone\b|\bnon\b|no education|never|pre-?school|pr[ée]scolaire|"
                        r"prescolar|\bECE\b|aucun|ningun|pre-?primary", re.I)),
    ("higher", re.compile(r"higher|(?<!non )tertiary|(?<!pre)universit|post-?secondary|college|"
                          r"sup[ée]rieur|superior", re.I)),
    ("secondary", re.compile(r"second(?:a|ai)r|secundari|vocational|technical|t[ée]c\b|professional|"
                             r"moyen|preuniversit", re.I)),
    ("primary", re.compile(r"(?<!pre-)(?<!pre)prim(?:a|ai)r|\bbasic\b", re.I)),
]  # fmt: skip
# A label joining two levels ("Pre-school or none/Primary") can't be split; it needs a decision.
_COMBINED = re.compile(r"\bor\b|/|\bou\b|\bo\b|,", re.I)

# Combined categories, mapped to the level most women in them reached. Among women 15–49 in
# these countries, having no schooling at all is close to zero, so "none or primary" is primary;
# Turkmenistan's "primary or secondary" is its 12-year general school.
EDU_OVERRIDES: dict[str, str] = {
    "Primaria/Prescolar o ninguna": "primary",  # Cuba 2019
    "Pre-school or none/Primary": "primary",  # Kyrgyzstan 2023
    "Professional primary/middle": "secondary",  # Kyrgyzstan 2023: vocational after basic school
    "Primary, pre-primary or none": "primary",  # Montenegro 2025
    "Primary or secondary": "secondary",  # Turkmenistan 2019
}


def edu_from_label(label: str) -> str | None:
    """Harmonize a MICS education label; ``None`` for missing codes.

    Raises for a label no rule recognizes, and for one that joins two levels without an entry in
    ``EDU_OVERRIDES``, so new surveys can't be misread silently.
    """
    if label in EDU_OVERRIDES:
        return EDU_OVERRIDES[label]
    if _SKIP.search(label):
        return None
    if _NON_TERTIARY.search(label):
        return "secondary"
    matched = [level for level, pattern in _LEVELS if pattern.search(label)]
    if not matched:
        raise ValueError(f"unrecognized MICS education label: {label!r}")
    if len(set(matched)) > 1 and _COMBINED.search(label):
        raise ValueError(f"MICS education label joins levels {matched}: {label!r}; "
                         "decide its level in EDU_OVERRIDES")  # fmt: skip
    return matched[0]


@dataclass(frozen=True)
class MicsSurvey:
    survey_id: str  # e.g. NG2021MICS
    iso3: str
    fieldwork: tuple[int, int]


def read_births(folder: Path, survey: MicsSurvey) -> pl.DataFrame:
    with locate(folder, "bh.sav") as bh_path, locate(folder, "wm.sav") as wm_path:
        if bh_path is None or wm_path is None:
            raise FileNotFoundError(f"{folder}: MICS6 needs bh.sav and wm.sav")
        bh, _ = read_stat(bh_path, BH_COLUMNS)
        wm, labels = read_stat(wm_path, WM_COLUMNS)
    for name, df, req in (
        ("bh.sav", bh, ["hh1", "hh2", "ln", "bh3", "bh4c", "bh5"]),
        ("wm.sav", wm, ["hh1", "hh2", "ln", "hh6", "hh7", "wmweight", "wdoi", "welevel"]),
    ):
        missing = [c for c in req if c not in df.columns]
        if missing:
            raise ValueError(f"{survey.survey_id} {name}: not MICS6 layout, missing {missing}")

    lo, hi = survey.fieldwork
    year = 1900 + (int(wm["wdoi"].median()) - 1) // 12  # type: ignore[arg-type]
    if not lo <= year <= hi:
        raise ValueError(f"{survey.survey_id}: interviews date to {year}, not {lo}–{hi}")

    edu_map = {k: edu_from_label(v) for k, v in labels.get("welevel", {}).items()}
    print("  education: " + "; ".join(f"{labels['welevel'][k]} → {v}" for k, v in edu_map.items()))
    region_map = labels.get("hh7", {})
    has = set(wm.columns)
    keys = ["hh1", "hh2", "ln"]
    df = bh.with_columns(pl.col(k).cast(pl.Int64) for k in keys).join(
        wm.with_columns(pl.col(k).cast(pl.Int64) for k in keys), on=keys, how="inner"
    )
    out = df.filter(pl.col("wmweight") > 0).select(
        pl.lit(survey.survey_id).alias("survey_id"),
        pl.lit("mics").alias("source"),
        pl.lit(survey.iso3).alias("iso3"),
        pl.col("psu" if "psu" in has else "hh1").alias("cluster"),
        (pl.col("stratum") if "stratum" in has else pl.lit(None)).alias("strata"),
        pl.col("wmweight").alias("weight"),
        cmc_year(pl.col("wdoi")).alias("interview_year"),
        pl.col("hh7").alias("region_code"),
        pl.col("hh7").replace_strict(region_map, default=None, return_dtype=pl.String)
        .alias("region_label"),
        (pl.col("hh6") == 1).alias("urban"),
        (pl.col("windex5") if "windex5" in has else pl.lit(None)).alias("wealth_quintile"),
        (pl.col("wscore") if "wscore" in has else pl.lit(None)).alias("wealth_score"),
        pl.concat_str([pl.col(k).cast(pl.String) for k in keys], separator=":")
        .alias("mother_id"),
        cmc_year(pl.col("bh4c")).alias("child_birth_year"),
        cmc_month(pl.col("bh4c")).alias("child_birth_month"),
        pl.col("bh3").replace_strict({1: "male", 2: "female"}, default=None,
                                     return_dtype=pl.String).alias("child_sex"),
        (pl.col("bh5") == 1).alias("alive"),
        (pl.col("bh9c") if "bh9c" in bh.columns else pl.lit(None)).alias("age_at_death_months"),
        (cmc_year(pl.col("wdob")) if "wdob" in has else pl.lit(None)).alias("mother_birth_year"),
        pl.col("welevel").replace_strict(edu_map, default=None, return_dtype=pl.String)
        .alias("mother_edu"),
        pl.lit("attended").alias("mother_edu_basis"),
    )  # fmt: skip
    return normalize_weights(conform(out, BIRTHS))
