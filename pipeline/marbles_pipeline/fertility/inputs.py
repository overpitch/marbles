"""Readers for fertility by age (WPP 2024) and by schooling (WIC2023).

- **WPP 2024 fertility by 5-year age group** (``WPP2024_Fertility_by_Age5.csv.gz``): births per
  1,000 women by age group of mother (10-14 to 50-54), every year 1950-2100, for the medium
  variant and, from 2024, the lower and upper bounds of the 80% probabilistic interval.
- **WIC2023 projections V15** (``ASFR_AE_SSPs_V15.csv``): births per 1,000 women by 5-year age
  group (15-19 to 45-49) and level of schooling completed, every five years 2020-2095, by
  scenario. Only the SSP2 (medium) base period 2020-2025 is read; some rates are slightly negative
  (an artefact of the projection model) and are clipped to zero.
"""

from __future__ import annotations

import polars as pl

from ..fetch import source_dir
from ..migration.inputs import _wpp_locations
from ..schooling.inputs import WIC_LEVELS

VARIANTS = {"Medium": "medium", "Lower 80 PI": "lower", "Upper 80 PI": "upper"}
MIN_AGE, MAX_AGE = 10, 54  # WPP's youngest and oldest age groups of mother
WIC_PERIOD = 2020


def wpp_asfr() -> pl.DataFrame:
    """iso3, variant (medium/lower/upper), year, age (group lower bound), asfr (per woman)."""
    path = source_dir("wpp2024-fertility") / "WPP2024_Fertility_by_Age5.csv.gz"
    df: pl.DataFrame = (
        pl.read_csv(path, columns=["ISO3_code", "Variant", "Time", "AgeGrpStart", "ASFR"],
                    infer_schema_length=0)
        .filter(pl.col("ISO3_code").is_not_null() & pl.col("Variant").is_in(list(VARIANTS)))
        .select(
            pl.col("ISO3_code").alias("iso3"),
            pl.col("Variant").replace_strict(VARIANTS).alias("variant"),
            pl.col("Time").cast(pl.Int64).alias("year"),
            pl.col("AgeGrpStart").cast(pl.Int64).alias("age"),
            (pl.col("ASFR").cast(pl.Float64) / 1000).alias("asfr"),
        )
        .sort("iso3", "variant", "year", "age")
    )  # fmt: skip
    return df


def wic_tfr_by_level() -> pl.DataFrame:
    """iso3, level (0-5), tfr: total fertility by the woman's schooling, SSP2, 2020-2025."""
    loc = _wpp_locations()
    path = source_dir("wic2023-projections") / "ASFR_AE_SSPs_V15.csv"
    df: pl.DataFrame = (
        pl.read_csv(path, columns=["region", "Time", "edu", "agest", "SSP2"],
                    infer_schema_length=10000)
        .filter(pl.col("Time") == WIC_PERIOD)
        .with_columns(
            pl.col("region").str.strip_prefix("reg").cast(pl.Int64)
            .replace_strict(loc, default=None).alias("iso3"),
            pl.col("edu").replace_strict(WIC_LEVELS, return_dtype=pl.Int64).alias("level"),
        )
        .filter(pl.col("iso3").is_not_null())
        .group_by("iso3", "level")
        .agg((pl.col("SSP2").clip(lower_bound=0.0).sum() * 5 / 1000).alias("tfr"))
        .sort("iso3", "level")
    )  # fmt: skip
    return df
