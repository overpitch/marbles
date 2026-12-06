"""DHS recode files (Stata) → harmonized births (BR) and persons (PR).

Expects a survey folder such as ``data/restricted/dhs/NG2018DHS/`` holding the DHS downloads
as delivered (``NGBR7BDT.ZIP`` …) or unpacked (``NGBR7BFL.DTA`` …). Variable names follow the
DHS Recode Manual (DHS-VII); older phases lack some variables, which then come through as null.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import polars as pl

from .files import ValueLabels, locate, read_stat
from .schema import BIRTHS, PERSONS, cmc_month, cmc_year, conform, normalize_weights

# Surveys whose dates are recorded in a local calendar, as months to add to reach the
# Gregorian century-month code (DHS Recode Manual, "Dates in non-Gregorian calendars").
CALENDAR_OFFSET_MONTHS: dict[str, int] = {
    "NP": -681,  # Nepal: Vikram Samvat, about 56 years 8 months ahead
    "ET": 92,  # Ethiopia: Ethiopian calendar, about 7 years 8 months behind
}

_EDU = {0: "none", 1: "primary", 2: "secondary", 3: "higher"}  # v106, hv106, v701

BR_COLUMNS = [
    "caseid", "v001", "v005", "v008", "v011", "v021", "v022", "v023", "v024", "v025",
    "v106", "v190", "v191", "v701", "b3", "b4", "b5", "b7",
]  # fmt: skip
PR_COLUMNS = [
    "hhid", "hvidx", "hv001", "hv005", "hv008", "hv021", "hv022", "hv023", "hv024", "hv025",
    "hv104", "hv105", "hv106", "hv112", "hv114", "hv270", "hv271",
]  # fmt: skip

SURVEY_ID = re.compile(r"^(?P<cc>[A-Z]{2})(?P<year>\d{4})(?P<type>[A-Z]+)$")


@dataclass(frozen=True)
class DhsSurvey:
    survey_id: str  # DHS API SurveyId, e.g. NG2018DHS
    iso3: str
    # Fieldwork start and end years from the DHS API; used to check the calendar.
    fieldwork: tuple[int, int] | None = None

    @property
    def country_code(self) -> str:
        m = SURVEY_ID.match(self.survey_id)
        if not m:
            raise ValueError(f"not a DHS survey id: {self.survey_id}")
        return m["cc"]

    @property
    def nominal_year(self) -> int:
        m = SURVEY_ID.match(self.survey_id)
        assert m
        return int(m["year"])


def _edu(col: str) -> pl.Expr:
    return pl.col(col).replace_strict(_EDU, default=None, return_dtype=pl.String)


def _region_label(labels: ValueLabels, var: str) -> pl.Expr:
    mapping = labels.get(var, {})
    return pl.col(var).replace_strict(mapping, default=None, return_dtype=pl.String)


def _calendar_offset(survey: DhsSurvey, interview_cmc: pl.Series) -> int:
    offset = CALENDAR_OFFSET_MONTHS.get(survey.country_code, 0)
    median = interview_cmc.median()
    if median is None:
        raise ValueError(f"{survey.survey_id}: no interview dates")
    year = 1900 + (int(median) + offset - 1) // 12  # type: ignore[arg-type]
    lo, hi = survey.fieldwork or (survey.nominal_year - 1, survey.nominal_year + 1)
    if not lo <= year <= hi:
        raise ValueError(
            f"{survey.survey_id}: interviews date to {year}, outside fieldwork {lo}–{hi}. "
            "The survey may use a local calendar; add its offset to CALENDAR_OFFSET_MONTHS."
        )
    return offset


def _check(df: pl.DataFrame, required: list[str], what: str) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"{what}: required variables missing: {missing}")


def read_births(folder: Path, survey: DhsSurvey) -> pl.DataFrame:
    with locate(folder, "??BR*.DTA") as path:
        if path is None:
            raise FileNotFoundError(f"{folder}: no births recode (??BR*.DTA)")
        df, labels = read_stat(path, BR_COLUMNS)
    _check(df, ["caseid", "v001", "v005", "v008", "v024", "v025", "b3", "b4", "b5"], "BR")
    off = _calendar_offset(survey, df["v008"])
    has = set(df.columns)
    out = df.select(
        pl.lit(survey.survey_id).alias("survey_id"),
        pl.lit("dhs").alias("source"),
        pl.lit(survey.iso3).alias("iso3"),
        pl.col("v021" if "v021" in has else "v001").alias("cluster"),
        pl.col("v022" if "v022" in has else "v023").alias("strata")
        if {"v022", "v023"} & has
        else pl.lit(None).alias("strata"),
        (pl.col("v005") / 1_000_000).alias("weight"),
        cmc_year(pl.col("v008") + off).alias("interview_year"),
        pl.col("v024").alias("region_code"),
        _region_label(labels, "v024").alias("region_label"),
        (pl.col("v025") == 1).alias("urban"),
        (pl.col("v190") if "v190" in has else pl.lit(None)).alias("wealth_quintile"),
        (pl.col("v191") / 100_000 if "v191" in has else pl.lit(None)).alias("wealth_score"),
        pl.col("caseid").cast(pl.String).str.strip_chars().alias("mother_id"),
        cmc_month(pl.col("v008") + off).alias("interview_month"),
        cmc_year(pl.col("b3") + off).alias("child_birth_year"),
        cmc_month(pl.col("b3") + off).alias("child_birth_month"),
        pl.col("b4").replace_strict({1: "male", 2: "female"}, return_dtype=pl.String)
        .alias("child_sex"),
        (pl.col("b5") == 1).alias("alive"),
        (pl.col("b7") if "b7" in has else pl.lit(None)).alias("age_at_death_months"),
        (cmc_year(pl.col("v011") + off) if "v011" in has else pl.lit(None))
        .alias("mother_birth_year"),
        (_edu("v106") if "v106" in has else pl.lit(None)).alias("mother_edu"),
        pl.lit("attended").alias("mother_edu_basis"),
        (_edu("v701") if "v701" in has else pl.lit(None)).alias("partner_edu"),
    )  # fmt: skip
    return normalize_weights(conform(out, BIRTHS))


def read_persons(folder: Path, survey: DhsSurvey) -> pl.DataFrame:
    with locate(folder, "??PR*.DTA") as path:
        if path is None:
            raise FileNotFoundError(f"{folder}: no household member recode (??PR*.DTA)")
        df, labels = read_stat(path, PR_COLUMNS)
    _check(df, ["hhid", "hvidx", "hv001", "hv005", "hv008", "hv024", "hv025", "hv104"], "PR")
    off = _calendar_offset(survey, df["hv008"])
    has = set(df.columns)
    df = df.with_columns(pl.col("hhid").cast(pl.String).str.strip_chars())
    edu = (
        df.select(
            "hhid", pl.col("hvidx").cast(pl.Int64).alias("_line"), _edu("hv106").alias("_edu")
        )
        if "hv106" in has
        else None
    )
    interview_year = cmc_year(pl.col("hv008") + off)
    age = pl.when(pl.col("hv105") < 96).then(pl.col("hv105")) if "hv105" in has else None
    out = df.select(
        pl.lit(survey.survey_id).alias("survey_id"),
        pl.lit("dhs").alias("source"),
        pl.lit(survey.iso3).alias("iso3"),
        pl.col("hv021" if "hv021" in has else "hv001").alias("cluster"),
        pl.col("hv022" if "hv022" in has else "hv023").alias("strata")
        if {"hv022", "hv023"} & has
        else pl.lit(None).alias("strata"),
        (pl.col("hv005") / 1_000_000).alias("weight"),
        interview_year.alias("interview_year"),
        pl.col("hv024").alias("region_code"),
        _region_label(labels, "hv024").alias("region_label"),
        (pl.col("hv025") == 1).alias("urban"),
        (pl.col("hv270") if "hv270" in has else pl.lit(None)).alias("wealth_quintile"),
        (pl.col("hv271") / 100_000 if "hv271" in has else pl.lit(None)).alias("wealth_score"),
        pl.col("hhid").alias("household_id"),
        pl.concat_str(pl.col("hhid"), pl.col("hvidx").cast(pl.String), separator=":")
        .alias("person_id"),
        pl.col("hv104").replace_strict({1: "male", 2: "female"}, default=None,
                                       return_dtype=pl.String).alias("sex"),
        (age if age is not None else pl.lit(None)).alias("age"),
        # From age at interview, so accurate to within a year.
        ((interview_year - age) if age is not None else pl.lit(None)).alias("birth_year"),
        (_edu("hv106") if "hv106" in has else pl.lit(None)).alias("edu"),
        pl.lit("attended").alias("edu_basis"),
        pl.col("hhid").alias("_hh"),
        (pl.col("hv112") if "hv112" in has else pl.lit(None)).cast(pl.Int64).alias("_mother"),
        (pl.col("hv114") if "hv114" in has else pl.lit(None)).cast(pl.Int64).alias("_father"),
    )  # fmt: skip
    if edu is not None:
        for parent in ("mother", "father"):
            out = out.join(
                edu.rename({"_edu": f"{parent}_edu", "hhid": "_hh", "_line": f"_{parent}"}),
                on=["_hh", f"_{parent}"],
                how="left",
            )
    out = out.drop("_hh", "_mother", "_father")
    return normalize_weights(conform(out, PERSONS))
