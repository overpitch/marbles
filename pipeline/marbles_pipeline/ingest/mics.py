"""UNICEF MICS6 files (SPSS) → harmonized births and persons.

Expects a survey folder such as ``data/restricted/mics/MNG_2018_MICS6_v01_M/`` with the MICS6
SPSS files ``bh.sav`` (birth history), ``wm.sav`` (women) and ``hl.sav`` (household members),
or the zip they come in. Earlier rounds (MICS3–5) name variables differently and are refused
until mapped.

Parents' education in ``persons`` comes from each parent's own roster entry (``ED4``/``ED5A``),
joined by the parent's line number (``HL14``/``HL18``). MICS's derived ``felevel`` is not used:
in several surveys its "father not in the household" code collides with the top level.

MICS education levels are country-specific (``welevel``), so they are harmonized by their
value labels; an unrecognized label stops the read rather than guessing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import polars as pl

from .files import locate, read_stat
from .schema import BIRTHS, PERSONS, cmc_month, cmc_year, conform, normalize_weights

WM_COLUMNS = [
    "HH1", "HH2", "LN", "HH6", "HH7", "wmweight", "stratum", "PSU", "WDOI", "WDOB",
    "welevel", "windex5", "windex10", "wscore",
]  # fmt: skip
HL_COLUMNS = [
    "HH1", "HH2", "HL1", "HL4", "HL6", "HH6", "HH7", "hhweight", "stratum", "PSU", "HH5Y",
    "HL14", "HL18", "ED4", "ED5A", "ED5B", "windex5", "windex10", "wscore",
]  # fmt: skip
BH_COLUMNS = ["HH1", "HH2", "LN", "BHLN", "BH3", "BH4C", "BH5", "BH9C"]

_SKIP = re.compile(
    r"missing|don'?t know|\bdk\b|no response|not stated|\bnsp\b|manquant|ignorad|\bns\b|"
    r"non r[ée]ponse|no responde|no sabe|no information|not in the household|pas dans le m[ée]nage",
    re.I,
)
# Checked before anything else: ISCED 4, post-secondary but not tertiary, is secondary here.
_NON_TERTIARY = re.compile(r"non[- ]tertiary", re.I)
_LEVELS: list[tuple[str, re.Pattern[str]]] = [
    ("none", re.compile(r"\bnone\b|\bnon\b|no education|never|pre-?school|pr[ée]scolaire|"
                        r"prescolar|\bECE\b|aucun|ningun|pre-?primary", re.I)),
    ("higher", re.compile(r"higher|(?<!non )tertiary|(?<!pre)universit|post-?secondary|college|"
                          r"sup[ée]rieur|superior", re.I)),
    ("secondary", re.compile(r"second(?:a|ai)r|secundari|vocational|technical|t[ée]c\b|"
                             r"professional|moyen|preuniversit", re.I)),
    ("primary", re.compile(r"(?<!pre-)(?<!pre)prim(?:a|ai)r|\bbasic\b", re.I)),
]  # fmt: skip
# A label joining two levels ("Pre-school or none/Primary") can't be split; it needs a decision.
_COMBINED = re.compile(r"\bor\b|/|\bou\b|\bo\b|,", re.I)

# Labels no general rule can read, decided one by one (matched case-insensitively). Combined
# categories go to the level most women in them reached: among women 15–49 in these countries,
# having no schooling at all is close to zero, so "none or primary" is primary; Turkmenistan's
# "primary or secondary" is its 12-year general school.
EDU_OVERRIDES: dict[str, str] = {
    "Primaria/Prescolar o ninguna": "primary",  # Cuba 2019
    "Pre-school or none/Primary": "primary",  # Kyrgyzstan 2023
    "Professional primary/middle": "secondary",  # Kyrgyzstan 2023: vocational after basic school
    "Primary, pre-primary or none": "primary",  # Montenegro 2025
    "Primary or secondary": "secondary",  # Turkmenistan 2019
    "Educación de la primera infancia (preescolar)": "none",  # Cuba 2019 roster
    "Técnico medio": "secondary",  # Cuba 2019: mid-level technical school
    "Early childhood education": "none",  # Montenegro 2025 roster
    "Diploma (5 years after intermediate)": "secondary",  # Iraq 2018: vocational institute
    "Diploma": "higher",  # Iraq 2018: two-year institute after secondary (short-cycle tertiary)
    "Bachelors degree": "higher",  # Iraq 2018
    "Certificate (VCE / TCE)": "secondary",  # Thailand 2022: upper-secondary vocational
    "Diploma (HVC / CTV / HTC)": "higher",  # Thailand 2022: higher vocational
    "Bachelor degree": "higher",  # Thailand 2022
    "Master degree": "higher",  # Thailand 2022
    "Doctoral degree": "higher",  # Thailand 2022
    "Adult education": "primary",  # Tunisia 2018: literacy classes, about primary level
}
_OVERRIDES = {k.casefold(): v for k, v in EDU_OVERRIDES.items()}

# Single-structure general schools whose roster level spans primary and secondary grades: the
# roster's level code and the last grade that counts as primary.
GENERAL_SCHOOL: dict[str, tuple[int, int]] = {
    "MNG": (1, 5),  # Mongolia: "Secondary school", grades 1–12; primary is grades 1–5
    "TKM": (1, 4),  # Turkmenistan: "Secondary (1-11)"; primary is grades 1–4
}


def edu_from_label(label: str) -> str | None:
    """Harmonize a MICS education label; ``None`` for missing codes.

    Raises for a label no rule recognizes, and for one that joins two levels without an entry in
    ``EDU_OVERRIDES``, so new surveys can't be misread silently.
    """
    if label.casefold() in _OVERRIDES:
        return _OVERRIDES[label.casefold()]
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
        (pl.col("windex10") if "windex10" in has else pl.lit(None)).alias("wealth_decile"),
        (pl.col("wscore") if "wscore" in has else pl.lit(None)).alias("wealth_score"),
        pl.concat_str([pl.col(k).cast(pl.String) for k in keys], separator=":")
        .alias("mother_id"),
        cmc_month(pl.col("wdoi")).alias("interview_month"),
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


def read_persons(folder: Path, survey: MicsSurvey) -> pl.DataFrame:
    """Household members (``hl.sav``) with their own and their co-resident parents' education."""
    with locate(folder, "hl.sav") as hl_path:
        if hl_path is None:
            raise FileNotFoundError(f"{folder}: no household members file (hl.sav)")
        hl, labels = read_stat(hl_path, HL_COLUMNS)
    req = ["hh1", "hh2", "hl1", "hl4", "hl6", "hh6", "hh7", "hhweight", "ed4", "ed5a"]
    missing = [c for c in req if c not in hl.columns]
    if missing:
        raise ValueError(f"{survey.survey_id} hl.sav: not MICS6 layout, missing {missing}")

    level_map = {k: edu_from_label(v) for k, v in labels.get("ed5a", {}).items()}
    print("  roster education: "
          + "; ".join(f"{labels['ed5a'][k]} → {v}" for k, v in level_map.items()))  # fmt: skip
    edu = (
        pl.when(pl.col("ed4") == 2)
        .then(pl.lit("none"))
        .otherwise(pl.col("ed5a").replace_strict(level_map, default=None, return_dtype=pl.String))
    )
    general = GENERAL_SCHOOL.get(survey.iso3)
    if general and "ed5b" in hl.columns:
        code, last_primary = general
        edu = (
            pl.when((pl.col("ed5a") == code) & (pl.col("ed5b") <= last_primary))
            .then(pl.lit("primary"))
            .otherwise(edu)
        )
    keys = ["hh1", "hh2"]
    has = set(hl.columns)
    hl = hl.with_columns(pl.col(k).cast(pl.Int64) for k in [*keys, "hl1"]).with_columns(
        edu.alias("_edu")
    )
    year = int(hl["hh5y"].median()) if "hh5y" in has else survey.fieldwork[0]  # type: ignore[arg-type]
    age = pl.when(pl.col("hl6") < 95).then(pl.col("hl6"))
    region_map = labels.get("hh7", {})
    out = hl.filter(pl.col("hhweight") > 0).select(
        pl.lit(survey.survey_id).alias("survey_id"),
        pl.lit("mics").alias("source"),
        pl.lit(survey.iso3).alias("iso3"),
        pl.col("psu" if "psu" in has else "hh1").alias("cluster"),
        (pl.col("stratum") if "stratum" in has else pl.lit(None)).alias("strata"),
        pl.col("hhweight").alias("weight"),
        pl.lit(year).alias("interview_year"),
        pl.col("hh7").alias("region_code"),
        pl.col("hh7").replace_strict(region_map, default=None, return_dtype=pl.String)
        .alias("region_label"),
        (pl.col("hh6") == 1).alias("urban"),
        (pl.col("windex5") if "windex5" in has else pl.lit(None)).alias("wealth_quintile"),
        (pl.col("windex10") if "windex10" in has else pl.lit(None)).alias("wealth_decile"),
        (pl.col("wscore") if "wscore" in has else pl.lit(None)).alias("wealth_score"),
        pl.concat_str([pl.col(k).cast(pl.String) for k in keys], separator=":")
        .alias("household_id"),
        pl.concat_str([pl.col(k).cast(pl.String) for k in [*keys, "hl1"]], separator=":")
        .alias("person_id"),
        pl.col("hl4").replace_strict({1: "male", 2: "female"}, default=None,
                                     return_dtype=pl.String).alias("sex"),
        age.alias("age"),
        (year - age).alias("birth_year"),
        pl.col("_edu").alias("edu"),
        pl.lit("attended").alias("edu_basis"),
        *keys,
        (pl.col("hl14") if "hl14" in has else pl.lit(None)).cast(pl.Int64).alias("_mother"),
        (pl.col("hl18") if "hl18" in has else pl.lit(None)).cast(pl.Int64).alias("_father"),
    )  # fmt: skip
    parents = hl.select(*keys, pl.col("hl1").alias("_line"), "_edu")
    for parent in ("mother", "father"):
        out = out.join(
            parents.rename({"_line": f"_{parent}", "_edu": f"{parent}_edu"}),
            on=[*keys, f"_{parent}"],
            how="left",
        )
    out = out.drop(*keys, "_mother", "_father")
    return normalize_weights(conform(out, PERSONS))


def add_wealth_deciles(births: pl.DataFrame, persons: pl.DataFrame) -> pl.DataFrame:
    """Fill missing ``wealth_decile`` from the wealth score, with cut points that split household
    members (weighted) into tenths, as MICS defines its deciles. For surveys that publish only
    quintiles (Tunisia 2018). The score's direction is taken from the published quintiles, since
    some surveys score the poorest highest (Tunisia 2018 does)."""
    if births["wealth_decile"].null_count() < births.height:
        return births
    pts = persons.select("wealth_score", "wealth_quintile", "weight").drop_nulls()
    if pts.is_empty():
        return births
    corr = pts.select(pl.corr("wealth_score", "wealth_quintile")).item()
    sign = -1.0 if corr is not None and corr < 0 else 1.0
    pts = pts.with_columns(pl.col("wealth_score") * sign).sort("wealth_score")
    births = births.with_columns((pl.col("wealth_score") * sign).alias("_score"))
    cum = (pts["weight"].cum_sum() / pts["weight"].sum()).to_list()
    scores = pts["wealth_score"].to_list()
    cuts = []
    j = 0
    for k in range(1, 10):
        while cum[j] < k / 10:
            j += 1
        cuts.append(scores[j])
    decile = pl.lit(1, dtype=pl.Int8)
    for c in cuts:
        decile = decile + (pl.col("_score") > c).cast(pl.Int8)
    return births.with_columns(
        pl.when(pl.col("_score").is_not_null()).then(decile).alias("wealth_decile")
    ).drop("_score")


def mother_edu_from_roster(births: pl.DataFrame, persons: pl.DataFrame) -> pl.DataFrame:
    """Take each mother's education from her own roster entry (``ED4``/``ED5A``), the same
    coding as fathers', keeping the women's file level (``welevel``) where the roster has none.
    ``welevel`` can be coarser: Iraq 2018 folds higher education into "Upper secondary +"."""
    roster = persons.select(
        pl.col("person_id").alias("mother_id"), pl.col("edu").alias("_roster_edu")
    )
    return (
        births.join(roster, on="mother_id", how="left")
        .with_columns(pl.coalesce("_roster_edu", "mother_edu").alias("mother_edu"))
        .drop("_roster_edu")
    )
