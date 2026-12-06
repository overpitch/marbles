"""Readers for the Wittgenstein Centre attainment tables and the World Bank GDIM.

- **WCDE v3** (``prop.rds``, SSP2): the share of residents with each level of schooling
  completed, by country, sex, 5-year age group and year, 1950-2100 every 5 years (1950-2015 a
  reconstruction, 2020 the base year, later years projections). Levels: no education,
  incomplete primary, primary, lower secondary, upper secondary, post-secondary (from 2020
  also split into short post-secondary, bachelor and master or higher, which are dropped here:
  the post-secondary row is their total).
- **GDIM 2023** (CSV): for each economy and 10-year birth cohort (1940s-1980s), the shares of
  parents and children in five completed levels (less than primary, primary, lower secondary,
  upper secondary, tertiary) and the 5 × 5 transition matrix between them. Rows with
  ``parent == "max"`` (the higher of the two parents) and ``child == "all"`` are used.

Countries are UN M49 codes in WCDE, mapped to ISO3 through WPP's location list.
"""

from __future__ import annotations

import warnings

import polars as pl

from ..fetch import source_dir
from ..migration.inputs import _wpp_locations

LEVELS = ("none", "somePrimary", "primary", "lowerSecondary", "upperSecondary", "postSecondary")
WCDE_LEVELS = {
    "No Education": 0,
    "Incomplete Primary": 1,
    "Primary": 2,
    "Lower Secondary": 3,
    "Upper Secondary": 4,
    "Post Secondary": 5,
}
WCDE_YEARS = list(range(1950, 2101, 5))
READ_AGE = "30--34"
BASE_YEAR = 2020


def wcde_shares() -> pl.DataFrame:
    """iso3, sex ("female"/"male"), year, age (lower bound), level (0-5), share (sums to 1 over
    levels). Ages 30-34 for every year, and every age from 30 in the base year 2020 (used for
    countries without a reconstruction)."""
    import rdata

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # R tibble classes read as plain data frames
        raw = rdata.read_rds(str(source_dir("wcde-v3") / "prop.rds"))
    raw = raw[raw["sex"].isin(["Female", "Male"])]
    raw = raw[(raw["age"] == READ_AGE) | (raw["year"] == BASE_YEAR)]
    df = (
        pl.from_pandas(raw)
        .with_columns(pl.col("age").str.extract(r"^(\d+)").cast(pl.Int64).alias("age"))
        .filter(pl.col("age") >= 30)
    )
    loc = _wpp_locations()
    df = (
        df.filter(pl.col("education").is_in(list(WCDE_LEVELS)))
        .with_columns(
            pl.col("country_code").cast(pl.Int64).replace_strict(loc, default=None).alias("iso3"),
            pl.col("sex").str.to_lowercase(),
            pl.col("year").cast(pl.Int64),
            pl.col("education").replace_strict(WCDE_LEVELS, return_dtype=pl.Int64).alias("level"),
            pl.col("prop").fill_nan(0.0).fill_null(0.0).clip(lower_bound=0.0),
        )
        .filter(pl.col("iso3").is_not_null())
    )
    out: pl.DataFrame = (
        df.group_by("iso3", "sex", "year", "age", "level").agg(pl.col("prop").sum())
        .with_columns((pl.col("prop") / pl.col("prop").sum().over("iso3", "sex", "year", "age"))
                      .alias("share"))
        .select("iso3", "sex", "year", "age", "level", "share")
        .sort("iso3", "sex", "year", "age", "level")
    )  # fmt: skip
    return out


def gdim_tables() -> pl.DataFrame:
    """iso3, cohort (decade start), obs, status, P1..P5, tm11..tm55 (floats; null if absent)."""
    path = source_dir("gdim-2023") / "GDIM_2023_03.csv"
    g = pl.read_csv(path, infer_schema_length=0)
    nums = ["obs"] + [f"P{j}" for j in range(1, 6)]
    nums += [f"tm{j}{k}" for j in range(1, 6) for k in range(1, 6)]
    return (
        g.filter((pl.col("parent") == "max") & (pl.col("child") == "all"))
        .select(pl.col("code").alias("iso3"), pl.col("cohort").cast(pl.Int64), "status",
                *[pl.col(c).cast(pl.Float64, strict=False) for c in nums])
        .sort("iso3", "cohort")
    )  # fmt: skip
