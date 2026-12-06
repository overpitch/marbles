"""IPUMS International census extracts (CSV) → harmonized persons.

Expects a CSV extract (IPUMS "CSV" data format, optionally gzipped) in
``data/restricted/ipums/<extract>/``, with at least these variables selected:
COUNTRY YEAR SAMPLE SERIAL PERNUM PERWT AGE SEX URBAN GEOLEV1 EDATTAIN, and ideally BIRTHYR
CHBORN NATIVITY MOMLOC POPLOC. One extract may hold many samples; each becomes its own
``survey_id`` (``IPUMS-<SAMPLE>``).

IPUMS ``EDATTAIN`` records the level *completed*, so ``edu_basis`` is "completed" here.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import polars as pl

from .schema import PERSONS, conform, normalize_weights

REQUIRED = ["COUNTRY", "YEAR", "SAMPLE", "SERIAL", "PERNUM", "PERWT", "AGE", "SEX", "URBAN",
            "GEOLEV1", "EDATTAIN"]  # fmt: skip
OPTIONAL = ["BIRTHYR", "CHBORN", "NATIVITY", "MOMLOC", "POPLOC", "STRATA", "GEO1_LABEL"]

# EDATTAIN: 1 less than primary completed, 2 primary, 3 secondary, 4 university; 0 NIU, 9 unknown.
_EDU = {1: "none", 2: "primary", 3: "secondary", 4: "higher"}


def find_extract(folder: Path) -> Path:
    files = sorted(folder.glob("*.csv")) + sorted(folder.glob("*.csv.gz"))
    if len(files) != 1:
        raise FileNotFoundError(f"{folder}: expected one IPUMS CSV extract, found {len(files)}")
    return files[0]


def read_persons(path: Path, iso3_by_numeric: Mapping[int, str]) -> pl.DataFrame:
    header = pl.read_csv(path, n_rows=0).columns
    missing = [c for c in REQUIRED if c not in header]
    if missing:
        raise ValueError(f"{path.name}: extract lacks required variables {missing}")
    cols = REQUIRED + [c for c in OPTIONAL if c in header]
    df = pl.read_csv(path, columns=cols, infer_schema_length=10_000)
    has = set(df.columns)
    unknown = set(df["COUNTRY"].unique().to_list()) - set(iso3_by_numeric)
    if unknown:
        raise ValueError(f"{path.name}: no ISO3 code for IPUMS COUNTRY {sorted(unknown)}")

    edu = pl.col("EDATTAIN").replace_strict(_EDU, default=None, return_dtype=pl.String)
    df = df.with_columns(
        pl.concat_str([pl.col("SAMPLE").cast(pl.String), pl.col("SERIAL").cast(pl.String)],
                      separator=":").alias("_hh"),
        edu.alias("_edu"),
    )  # fmt: skip
    out = df.select(
        pl.concat_str(pl.lit("IPUMS-"), pl.col("SAMPLE").cast(pl.String)).alias("survey_id"),
        pl.lit("ipums").alias("source"),
        pl.col("COUNTRY").replace_strict(dict(iso3_by_numeric), return_dtype=pl.String)
        .alias("iso3"),
        pl.lit(None).alias("cluster"),
        (pl.col("STRATA") if "STRATA" in has else pl.lit(None)).alias("strata"),
        pl.col("PERWT").alias("weight"),
        pl.col("YEAR").alias("interview_year"),
        pl.col("GEOLEV1").alias("region_code"),
        (pl.col("GEO1_LABEL") if "GEO1_LABEL" in has else pl.lit(None)).alias("region_label"),
        # URBAN: 1 rural, 2 urban, 9 unknown.
        pl.when(pl.col("URBAN") == 2).then(True).when(pl.col("URBAN") == 1).then(False)
        .alias("urban"),
        pl.col("_hh").alias("household_id"),
        pl.concat_str(pl.col("_hh"), pl.col("PERNUM").cast(pl.String), separator=":")
        .alias("person_id"),
        pl.col("SEX").replace_strict({1: "male", 2: "female"}, default=None,
                                     return_dtype=pl.String).alias("sex"),
        pl.when(pl.col("AGE") < 999).then(pl.col("AGE")).alias("age"),
        (pl.when(pl.col("BIRTHYR").is_between(1800, 2100)).then(pl.col("BIRTHYR"))
         if "BIRTHYR" in has else pl.col("YEAR") - pl.col("AGE")).alias("birth_year"),
        pl.col("_edu").alias("edu"),
        pl.lit("completed").alias("edu_basis"),
        # CHBORN: number of children; 98 unknown, 99 not in universe.
        (pl.when(pl.col("CHBORN") < 98).then(pl.col("CHBORN")) if "CHBORN" in has
         else pl.lit(None)).alias("children_ever_born"),
        # NATIVITY: 1 native-born, 2 foreign-born; 0 NIU, 9 unknown.
        (pl.when(pl.col("NATIVITY") == 2).then(True).when(pl.col("NATIVITY") == 1).then(False)
         if "NATIVITY" in has else pl.lit(None)).alias("foreign_born"),
        pl.col("_hh"),
        (pl.col("MOMLOC") if "MOMLOC" in has else pl.lit(0)).alias("_mother"),
        (pl.col("POPLOC") if "POPLOC" in has else pl.lit(0)).alias("_father"),
    )  # fmt: skip
    edu_by_line = df.select("_hh", pl.col("PERNUM").alias("_line"), "_edu")
    for parent in ("mother", "father"):
        out = out.join(
            edu_by_line.rename({"_line": f"_{parent}", "_edu": f"{parent}_edu"}),
            on=["_hh", f"_{parent}"],
            how="left",
        )
    out = out.drop("_hh", "_mother", "_father")
    return normalize_weights(conform(out, PERSONS))
