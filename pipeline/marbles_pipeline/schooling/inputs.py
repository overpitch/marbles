"""Readers for the Wittgenstein Centre attainment tables and the World Bank GDIM.

- **WIC2023 back-projection** (Zenodo, CC BY 4.0, ``BPJresult_AGE_V02.csv``): residents by
  country, sex, 5-year age group and level of schooling completed, 1950-2015, in thousands, for
  185 countries (a reconstruction run backwards from each country's latest census or survey).
- **WIC2023 projections V15** (Zenodo, CC BY 4.0, ``PROJresult_AGE_SSP2_V15.csv``): the same by
  age, sex and level for 2020 (base year) to 2100 on the SSP2 (medium) scenario, for 200
  countries. V15 is the vintage the Wittgenstein Centre Data Explorer serves.

  Levels in both: e1 no education, e2 some primary, e3 primary, e4 lower secondary, e5 upper
  secondary, e6 post-secondary.
- **GDIM 2023** (CSV): for each economy and 10-year birth cohort (1940s-1980s), the shares of
  parents and children in five completed levels (less than primary, primary, lower secondary,
  upper secondary, tertiary) and the 5 × 5 transition matrix between them. Rows with
  ``parent == "max"`` (the higher of the two parents) and ``child == "all"`` are used.

Countries are UN M49 codes (``reg<code>``) in the WIC files, mapped to ISO3 through WPP's
location list.
"""

from __future__ import annotations

import polars as pl

from ..fetch import source_dir
from ..migration.inputs import _wpp_locations

LEVELS = ("none", "somePrimary", "primary", "lowerSecondary", "upperSecondary", "postSecondary")
WIC_LEVELS = {f"e{k + 1}": k for k in range(len(LEVELS))}
READ_AGE = 30
BASE_YEAR = 2020
_COLS = ["region", "Time", "sex", "edu", "agest", "pop"]


def _shares(df: pl.DataFrame) -> pl.DataFrame:
    loc = _wpp_locations()
    out: pl.DataFrame = (
        df.with_columns(
            pl.col("region").str.strip_prefix("reg").cast(pl.Int64)
            .replace_strict(loc, default=None).alias("iso3"),
            pl.col("sex").replace_strict({"f": "female", "m": "male"}),
            pl.col("Time").cast(pl.Int64).alias("year"),
            pl.col("agest").cast(pl.Int64).alias("age"),
            pl.col("edu").replace_strict(WIC_LEVELS, return_dtype=pl.Int64).alias("level"),
            pl.col("pop").cast(pl.Float64).clip(lower_bound=0.0),
        )
        .filter(pl.col("iso3").is_not_null())
        .group_by("iso3", "sex", "year", "age", "level").agg(pl.col("pop").sum())
        .with_columns((pl.col("pop") / pl.col("pop").sum().over("iso3", "sex", "year", "age"))
                      .alias("share"))
        .select("iso3", "sex", "year", "age", "level", "share")
    )  # fmt: skip
    return out


def wcde_shares() -> pl.DataFrame:
    """iso3, sex ("female"/"male"), year, age (lower bound), level (0-5), share (sums to 1 over
    levels). Ages 30-34 for 1950-2100 (reconstruction to 2015, projections from 2020), and every
    age from 30 in the base year 2020 (used for countries without a reconstruction)."""
    bpj = (
        pl.read_csv(source_dir("wic2023-backprojection") / "BPJresult_AGE_V02.csv",
                    columns=_COLS, infer_schema_length=10000)
        .filter((pl.col("agest") == READ_AGE) & (pl.col("Time") < BASE_YEAR))
    )  # fmt: skip
    proj = (
        pl.read_csv(source_dir("wic2023-projections") / "PROJresult_AGE_SSP2_V15.csv",
                    columns=[*_COLS, "region_level"], infer_schema_length=10000)
        .filter((pl.col("region_level") == "country")
                & ((pl.col("agest") == READ_AGE)
                   | ((pl.col("Time") == BASE_YEAR) & (pl.col("agest") >= READ_AGE))))
        .select(_COLS)
    )  # fmt: skip
    return pl.concat([_shares(bpj), _shares(proj)]).sort("iso3", "sex", "year", "age", "level")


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
