"""Readers for the published tables behind the family a drawn person is born into.

- **WUP 2025, national definitions** (``WUP2025-DB-National-Definitions-Population-Data.csv.gz``,
  CC BY 3.0 IGO): the share of each country's population living in urban areas, as each country
  defines them, every year 1950-2050 (mid-year).
- **DHS STATcompiler** (published survey tables, DHS Program terms of use): the household
  population by wealth quintile in urban and in rural areas (``HC_WIXQ_P_*`` by residence), and
  women's and men's schooling by wealth quintile (``ED_EDUC_W_*`` and ``ED_EDUC_M_*``: no
  schooling, some primary, primary completed, some secondary, secondary completed, more than
  secondary), for every survey that tabulates them.
- **WCDE 1950 by age** (WIC2023 back-projection, CC BY 4.0): schooling of residents of every age
  in 1950, for parents born before 1918, whose cohort is not yet 30 in any WCDE year.
- **WPP 2024 births by age of mother** (``PASFR``, CC BY 3.0 IGO): the share of a year's births
  to mothers in each 5-year age group, 1950-2100.
"""

from __future__ import annotations

import json
import math
from typing import Any

import polars as pl

from ..fetch import fetch_url, load_lock, save_lock, source_dir
from ..geo.dhs_regions import API, surveys
from ..schooling.inputs import _COLS, _shares

SOURCE_ID = "dhs-statcompiler-family"
QUINTILES = ("Lowest", "Second", "Middle", "Fourth", "Highest")
WEALTH_IDS = ["HC_WIXQ_P_LOW", "HC_WIXQ_P_2ND", "HC_WIXQ_P_MID", "HC_WIXQ_P_4TH", "HC_WIXQ_P_HGH"]
EDU_CODES = ["NED", "SPR", "CPR", "SSC", "CSC", "HGH"]
EDU_IDS = {sex: [f"ED_EDUC_{sex[0].upper()}_{c}" for c in EDU_CODES] for sex in ("women", "men")}


def wup_urban() -> pl.DataFrame:
    """iso3, year, urban (share of the population in urban areas, mid-year), 1950-2050."""
    path = source_dir("wup2025-urban") / "WUP2025-DB-National-Definitions-Population-Data.csv.gz"
    df: pl.DataFrame = (
        pl.read_csv(path, columns=["ISO3_Code", "LocTypeName", "Category", "Year", "percPop"],
                    infer_schema_length=0)
        .filter((pl.col("LocTypeName") == "Country/Area") & (pl.col("Category") == "Urban"))
        .select(
            pl.col("ISO3_Code").alias("iso3"),
            pl.col("Year").cast(pl.Int64).alias("year"),
            (pl.col("percPop").cast(pl.Float64) / 100).alias("urban"),
        )
        .sort("iso3", "year")
    )  # fmt: skip
    return df


def wpp_births_by_mother_age() -> pl.DataFrame:
    """iso3, year, age (group lower bound, 10-50), share (of the year's births; medium)."""
    path = source_dir("wpp2024-fertility") / "WPP2024_Fertility_by_Age5.csv.gz"
    df: pl.DataFrame = (
        pl.read_csv(path, columns=["ISO3_code", "Variant", "Time", "AgeGrpStart", "PASFR"],
                    infer_schema_length=0)
        .filter(pl.col("ISO3_code").is_not_null() & (pl.col("Variant") == "Medium"))
        .select(
            pl.col("ISO3_code").alias("iso3"),
            pl.col("Time").cast(pl.Int64).alias("year"),
            pl.col("AgeGrpStart").cast(pl.Int64).alias("age"),
            (pl.col("PASFR").cast(pl.Float64) / 100).alias("share"),
        )
        .sort("iso3", "year", "age")
    )  # fmt: skip
    return df


def wcde_1950_by_age() -> pl.DataFrame:
    """iso3, sex, year (1950), age, level, share: WCDE's reconstruction for 1950, ages 30+."""
    bpj = pl.read_csv(
        source_dir("wic2023-backprojection") / "BPJresult_AGE_V02.csv",
        columns=_COLS,
        infer_schema_length=10000,
    ).filter((pl.col("Time") == 1950) & (pl.col("agest") >= 30))
    return _shares(bpj)


def _fetch(name: str, ids: list[str], category: str, verbose: bool) -> list[dict[str, Any]]:
    lock = load_lock()
    fields = "SurveyId,IndicatorId,CharacteristicCategory,CharacteristicLabel,Value,IsPreferred"
    rows: list[dict[str, Any]] = []
    page = 1
    try:
        while True:
            url = (f"{API}/data?f=json&indicatorIds={','.join(ids)}&breakdown=all"
                   f"&characteristicCategory={category}&perpage=5000&page={page}"
                   f"&returnFields={fields}")  # fmt: skip
            file = f"{name}_{page}.json"
            path = fetch_url(f"{SOURCE_ID}/{file}", url, source_dir(SOURCE_ID) / file, lock,
                             verbose=verbose)  # fmt: skip
            data = json.loads(path.read_text())
            rows.extend(data["Data"])
            if page >= int(data.get("TotalPages") or 1):
                break
            page += 1
    finally:
        save_lock(lock)
    return rows


def _num(v: Any) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


Values = dict[tuple[str, str], float]


def _collect(rows: list[dict[str, Any]], labels: tuple[str, ...]) -> dict[str, Values]:
    by: dict[str, Values] = {}
    for r in rows:
        if r["CharacteristicLabel"] not in labels or not r.get("IsPreferred"):
            continue
        v = _num(r["Value"])
        if v is not None:
            by.setdefault(r["SurveyId"], {})[(r["IndicatorId"], r["CharacteristicLabel"])] = v
    return by


def wealth_by_residence(*, verbose: bool = True) -> pl.DataFrame:
    """One row per survey: survey_id, iso3, year, urban (5 shares of the urban population by
    wealth quintile, poorest first), rural (the same for rural areas)."""
    meta = {r["survey_id"]: r for r in surveys(verbose=verbose).iter_rows(named=True)}
    by = _collect(_fetch("wealth_residence", WEALTH_IDS, "residence", verbose), ("Urban", "Rural"))
    out = []
    for sid, vals in sorted(by.items()):
        if sid not in meta or not meta[sid]["iso3"]:
            continue
        if not all((i, lab) in vals for i in WEALTH_IDS for lab in ("Urban", "Rural")):
            continue
        u = [vals[(i, "Urban")] for i in WEALTH_IDS]
        r = [vals[(i, "Rural")] for i in WEALTH_IDS]
        su, sr = sum(u), sum(r)
        if not (95 < su < 105 and 95 < sr < 105):
            continue
        out.append({"survey_id": sid, "iso3": meta[sid]["iso3"], "year": meta[sid]["year"],
                    "urban": [x / su for x in u], "rural": [x / sr for x in r]})  # fmt: skip
    return pl.DataFrame(out)


def schooling_by_wealth(sex: str, *, verbose: bool = True) -> pl.DataFrame:
    """One row per survey: survey_id, iso3, year, shares ([quintile][level], 5 × 6, each row
    summing to 1; levels: none, some primary, primary, some secondary, secondary, higher)."""
    meta = {r["survey_id"]: r for r in surveys(verbose=verbose).iter_rows(named=True)}
    ids = EDU_IDS[sex]
    by = _collect(_fetch(f"schooling_{sex}", ids, "wealth%20quintile", verbose), QUINTILES)
    out = []
    for sid, vals in sorted(by.items()):
        if sid not in meta or not meta[sid]["iso3"]:
            continue
        shares = []
        for q in QUINTILES:
            if not all((i, q) in vals for i in ids):
                break
            row = [vals[(i, q)] for i in ids]
            t = sum(row)
            if not 90 < t < 105:
                break
            shares.append([x / t for x in row])
        if len(shares) == len(QUINTILES):
            out.append({"survey_id": sid, "iso3": meta[sid]["iso3"], "year": meta[sid]["year"],
                        "shares": shares})  # fmt: skip
    return pl.DataFrame(out)
