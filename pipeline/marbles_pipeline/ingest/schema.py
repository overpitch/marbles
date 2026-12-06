"""Harmonized microdata schema: what every survey reader produces.

Two respondent-level tables, both kept under ``data/restricted/harmonized/`` and never shipped:

- **births**: one row per child in a birth history (DHS BR, MICS bh). The basis for birth
  hands (wealth and parents' education at birth) and child mortality gradients.
- **persons**: one row per person enumerated (DHS PR household members, IPUMS census persons).
  The basis for adult education, wealth and fertility tables, and parents' education where a
  parent lives in the same household.

Codes are harmonized to small vocabularies here so estimation code never sees source-specific
codes. Where sources measure a concept differently the difference is kept as data, not hidden:
``*_edu_basis`` says whether an education level was *attended* (DHS, MICS) or *completed*
(IPUMS ``EDATTAIN``).
"""

from __future__ import annotations

import polars as pl

EDU_LEVELS = ("none", "primary", "secondary", "higher")
EDU_BASES = ("attended", "completed")
SOURCES = ("dhs", "mics", "ipums")

Edu = pl.Enum(list(EDU_LEVELS))
EduBasis = pl.Enum(list(EDU_BASES))
Sex = pl.Enum(["female", "male"])
Source = pl.Enum(list(SOURCES))

_COMMON: dict[str, pl.DataType] = {
    "survey_id": pl.String(),
    "source": Source,
    "iso3": pl.String(),
    "cluster": pl.Int64(),
    "strata": pl.Int64(),
    "weight": pl.Float64(),  # survey weight, normalized to mean 1 within the survey
    "interview_year": pl.Int16(),
    "region_code": pl.Int64(),  # the survey's own first-level region (DHS v024, IPUMS GEOLEV1)
    "region_label": pl.String(),
    "urban": pl.Boolean(),
    "wealth_quintile": pl.Int8(),  # 1 = poorest fifth within the survey
    "wealth_decile": pl.Int8(),  # 1 = poorest tenth of household members within the survey
    "wealth_score": pl.Float64(),
}

BIRTHS: dict[str, pl.DataType] = {
    **_COMMON,
    "mother_id": pl.String(),
    "interview_month": pl.Int8(),  # with interview_year: censors exposure in the birth history
    "child_birth_year": pl.Int16(),
    "child_birth_month": pl.Int8(),
    "child_sex": Sex,
    "alive": pl.Boolean(),
    "age_at_death_months": pl.Int16(),
    "mother_birth_year": pl.Int16(),
    "mother_edu": Edu,
    "mother_edu_basis": EduBasis,
    # DHS v701 / MICS: the mother's current partner, who is usually but not always the father.
    "partner_edu": Edu,
}

PERSONS: dict[str, pl.DataType] = {
    **_COMMON,
    "household_id": pl.String(),
    "person_id": pl.String(),
    "sex": Sex,
    "age": pl.Int16(),
    "birth_year": pl.Int16(),
    "edu": Edu,
    "edu_basis": EduBasis,
    "children_ever_born": pl.Int16(),
    "foreign_born": pl.Boolean(),
    # Parents' education where the parent lives in the same household (else null).
    "mother_edu": Edu,
    "father_edu": Edu,
}

TABLES = {"births": BIRTHS, "persons": PERSONS}


def conform(df: pl.DataFrame, schema: dict[str, pl.DataType]) -> pl.DataFrame:
    """Cast to the schema, add absent columns as null, and refuse unknown ones."""
    extra = set(df.columns) - set(schema)
    if extra:
        raise ValueError(f"columns not in the harmonized schema: {sorted(extra)}")
    return df.select(
        [
            (pl.col(c) if c in df.columns else pl.lit(None)).cast(t, strict=True).alias(c)
            for c, t in schema.items()
        ]
    )


def normalize_weights(df: pl.DataFrame) -> pl.DataFrame:
    """Scale weights to mean 1 within each survey, so pooled surveys don't weight by size."""
    return df.with_columns(
        (pl.col("weight") / pl.col("weight").mean().over("survey_id")).alias("weight")
    )


def cmc_year(cmc: pl.Expr) -> pl.Expr:
    """Century-month code (months since Dec 1899; Jan 1900 = 1) → calendar year."""
    return (1900 + (cmc - 1) // 12).cast(pl.Int16)


def cmc_month(cmc: pl.Expr) -> pl.Expr:
    return ((cmc - 1) % 12 + 1).cast(pl.Int8)
