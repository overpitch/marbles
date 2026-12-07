"""Readers for the UN migrant stock tables and WPP population by age (all public, CC BY 3.0 IGO).

- **Stock by origin and destination** (International Migrant Stock 2024, Table 1): people born
  in each origin living in each destination at mid-year, 1990-2024, by sex.
- **Stock by age at destination** (International Migrant Stock 2020, Table 1): the foreign-born
  population of each destination by 5-year age group (75+ open) and sex, 1990-2020.
- **Population by age** (WPP 2024): every country's residents by 5-year age group and sex.
- **Stock by origin and destination, 1960-2000** (World Bank Global Bilateral Migration
  Database, CC BY 4.0; exported from DataBank to ``wb-gbmd/gbmd.csv``): people born in each
  origin living in each destination, by sex, at each census round. Places are World Bank
  codes, which are ISO3 for countries.

Places are UN M49 codes in the migrant tables; they are mapped to ISO3 through WPP's location
list, which keeps countries and drops regions and groupings.
"""

from __future__ import annotations

import re
from typing import Any

import polars as pl

from ..fetch import source_dir

IMS_YEARS = [1990, 1995, 2000, 2005, 2010, 2015, 2020, 2024]
WB_YEARS = [1960, 1970, 1980, 1990]
WB_FILE = "gbmd.csv"
AGE_GROUPS = [f"{a}-{a + 4}" for a in range(0, 75, 5)] + ["75+"]
SEXES = ("male", "female")


def _wpp_locations() -> dict[int, str]:
    path = source_dir("wpp2024-indicators") / "WPP2024_Demographic_Indicators_Medium.csv.gz"
    df = pl.read_csv(path, columns=["LocID", "ISO3_code", "LocTypeName"],
                     schema_overrides={"ISO3_code": pl.Utf8, "LocTypeName": pl.Utf8},
                     infer_schema_length=20000)  # fmt: skip
    df = df.filter(pl.col("LocTypeName") == "Country/Area").unique("LocID")
    return dict(zip(df["LocID"].to_list(), df["ISO3_code"].to_list(), strict=True))


def _num(v: object) -> float:
    """A table cell as a number; blanks and ".." (not available) count as zero."""
    try:
        return float(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0


def _sheet(path: str, sheet: str) -> tuple[pl.DataFrame, list[Any]]:
    import fastexcel

    raw = fastexcel.read_excel(path).load_sheet_by_name(sheet, header_row=None).to_polars()
    header_row = next(i for i, r in enumerate(raw.iter_rows()) if r[0] == "Index")
    return raw.slice(header_row + 1), list(raw.row(header_row))


def stock_by_origin() -> pl.DataFrame:
    """Long table: origin, dest (ISO3), sex, year, stock."""
    loc = _wpp_locations()
    path = source_dir("un-ims2024") / "undesa_pd_2024_ims_stock_by_sex_destination_and_origin.xlsx"
    body, _ = _sheet(str(path), "Table 1")
    # Index, destination name, coverage, data type, destination code, origin name, origin code,
    # then 8 years for both sexes, 8 for males, 8 for females.
    rows = []
    for r in body.iter_rows():
        try:
            dest, origin = loc.get(int(float(r[4]))), loc.get(int(float(r[6])))
        except (TypeError, ValueError):
            continue
        if dest is None or origin is None or dest == origin:
            continue
        for s, offset in (("male", 15), ("female", 23)):
            for k, year in enumerate(IMS_YEARS):
                v = r[offset + k]
                rows.append((origin, dest, s, year, _num(v)))
    return pl.DataFrame(rows, schema=["origin", "dest", "sex", "year", "stock"], orient="row")


def foreign_by_age() -> pl.DataFrame:
    """Long table: dest (ISO3), sex, year, group (0..15), foreign-born stock."""
    loc = _wpp_locations()
    path = source_dir("un-ims2020-age") / "undesa_pd_2020_ims_stock_by_age_sex_and_destination.xlsx"
    body, _ = _sheet(str(path), "Table 1")
    # Index, year, name, notes, code, data type, then 16 groups + total for both sexes, males,
    # females.
    n = len(AGE_GROUPS) + 1
    rows = []
    for r in body.iter_rows():
        try:
            dest, year = loc.get(int(float(r[4]))), int(float(r[1]))
        except (TypeError, ValueError):
            continue
        if dest is None:
            continue
        for s, block in (("male", 1), ("female", 2)):
            start = 6 + block * n
            for g in range(len(AGE_GROUPS)):
                v = r[start + g]
                rows.append((dest, s, year, g, _num(v)))
    return pl.DataFrame(rows, schema=["dest", "sex", "year", "group", "stock"], orient="row")


def population_by_age(years: list[int]) -> pl.DataFrame:
    """Residents by country, sex, year and IMS age group (thousands → persons)."""
    path = source_dir("wpp2024-population") / "WPP2024_PopulationByAge5GroupSex_Medium.csv.gz"
    df = pl.read_csv(path, columns=["ISO3_code", "LocTypeName", "Time", "AgeGrpStart",
                                    "PopMale", "PopFemale"],
                     schema_overrides={"ISO3_code": pl.Utf8, "LocTypeName": pl.Utf8},
                     infer_schema_length=20000)  # fmt: skip
    df = df.filter((pl.col("LocTypeName") == "Country/Area") & pl.col("Time").is_in(years))
    df = df.with_columns(
        (pl.col("AgeGrpStart") // 5).clip(upper_bound=len(AGE_GROUPS) - 1).alias("group")
    )
    out = df.group_by("ISO3_code", "Time", "group").agg(
        (pl.col("PopMale").sum() * 1000).alias("male"),
        (pl.col("PopFemale").sum() * 1000).alias("female"),
    )
    return out.unpivot(index=["ISO3_code", "Time", "group"], on=["male", "female"],
                       variable_name="sex", value_name="pop").rename(
        {"ISO3_code": "iso3", "Time": "year"})  # fmt: skip


def wb_stock() -> pl.DataFrame:
    """Long table: origin, dest (World Bank codes), sex, year, stock, for ``WB_YEARS``.

    Reads DataBank's CSV export (one row per origin, destination and sex; one column per year,
    headed like ``1960 [1960]``; ".." where there is no figure). Rows that are not one place to
    another place (refugees, totals, notes at the foot of the file) are dropped."""
    path = source_dir("wb-gbmd") / WB_FILE
    if not path.exists():
        raise FileNotFoundError(
            f"{path} is missing: export the Global Bilateral Migration database from DataBank "
            "(all origins, all destinations, female and male, 1960-2000) as CSV (see README)"
        )
    df = pl.read_csv(path, infer_schema_length=0, encoding="utf8-lossy")
    cols = {c: c.lower() for c in df.columns}

    def col(*words: str) -> str:
        return next(c for c, lc in cols.items() if all(w in lc for w in words))

    origin, dest, sex = col("origin", "code"), col("dest", "code"), col("gender", "name")
    years = {c: int(m.group(1)) for c in df.columns if (m := re.match(r"\s*(\d{4})", c))}
    df = df.filter(pl.col(origin).str.len_chars() == 3, pl.col(dest).str.len_chars() == 3)
    df = df.with_columns(pl.col(sex).str.to_lowercase().alias("sex")).filter(
        pl.col("sex").is_in(SEXES)
    )
    long = df.select(
        pl.col(origin).alias("origin"), pl.col(dest).alias("dest"), "sex",
        *[pl.col(c) for c in years],
    ).unpivot(index=["origin", "dest", "sex"], variable_name="col", value_name="v")  # fmt: skip
    long = long.with_columns(
        pl.col("col").replace_strict(years, return_dtype=pl.Int64).alias("year"),
        pl.col("v").cast(pl.Float64, strict=False).fill_null(0.0).alias("stock"),
    ).filter(pl.col("year").is_in(WB_YEARS) & (pl.col("origin") != pl.col("dest")))
    return long.select("origin", "dest", "sex", "year", "stock")
