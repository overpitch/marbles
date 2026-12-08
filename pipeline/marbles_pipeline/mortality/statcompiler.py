"""Published child mortality rates by household wealth fifth and by urban or rural residence,
from the DHS Program API.

Every DHS survey report tabulates infant mortality (1q0) and child mortality (4q1) for the ten
years before the survey by wealth quintile and by residence, with confidence intervals. These
are published aggregates (STATcompiler), public under the DHS Program's terms of use, so they
need no microdata registration and can ship in releases.
"""

from __future__ import annotations

import json
import math
from typing import Any

import polars as pl

from ..fetch import fetch_url, load_lock, save_lock, source_dir
from ..geo.dhs_regions import API, SOURCE_ID, surveys

INDICATORS = {"CM_ECMR_C_IMR": "infant", "CM_ECMR_C_CMR": "child"}
QUINTILE_LABELS = {"Lowest": 1, "Second": 2, "Middle": 3, "Fourth": 4, "Highest": 5}
RESIDENCE_LABELS = {"Urban": 1, "Rural": 0}
FILE = "mortality_by_wealth.json"
RESIDENCE_FILE = "mortality_by_residence.json"


def _fetch(verbose: bool, category: str = "wealth%20quintile", file: str = FILE) -> Any:
    lock = load_lock()
    fields = ("SurveyId,IndicatorId,CharacteristicCategory,CharacteristicLabel,Value,"
              "CILow,CIHigh,ByVariableLabel,IsPreferred")  # fmt: skip
    url = (
        f"{API}/data?f=json&indicatorIds={','.join(INDICATORS)}&breakdown=all"
        f"&characteristicCategory={category}&perpage=10000&returnFields={fields}"
    )
    try:
        path = fetch_url(f"{SOURCE_ID}/{file}", url, source_dir(SOURCE_ID) / file, lock,
                         verbose=verbose)  # fmt: skip
    finally:
        save_lock(lock)
    data = json.loads(path.read_text())
    if int(data.get("TotalPages") or 1) > 1:
        raise RuntimeError(f"{file}: more than one page; raise perpage")
    return data


def _num(v: Any) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def rates_by_wealth(*, verbose: bool = True) -> pl.DataFrame:
    """One row per survey × age band × wealth quintile: rate per 1,000 and its 95% interval.

    Only the ten-year rates by wealth quintile, the standard table, are kept.
    """
    meta = surveys(verbose=verbose).select("survey_id", "iso3", "year")
    rows = []
    for r in _fetch(verbose)["Data"]:
        q = QUINTILE_LABELS.get(r["CharacteristicLabel"])
        band = INDICATORS.get(r["IndicatorId"])
        if q is None or band is None or r["CharacteristicCategory"] != "Wealth quintile":
            continue
        if "Ten years" not in (r["ByVariableLabel"] or "Ten years"):
            continue
        rows.append(
            {
                "survey_id": r["SurveyId"],
                "band": band,
                "quintile": q,
                "rate": _num(r["Value"]),
                "ci_low": _num(r["CILow"]),
                "ci_high": _num(r["CIHigh"]),
            }
        )
    df = pl.DataFrame(
        rows,
        schema={"survey_id": pl.String, "band": pl.String, "quintile": pl.Int8,
                "rate": pl.Float64, "ci_low": pl.Float64, "ci_high": pl.Float64},
    )  # fmt: skip
    return (
        df.unique(["survey_id", "band", "quintile"], keep="first", maintain_order=True)
        .join(meta, on="survey_id", how="inner")
        .sort("iso3", "year", "survey_id", "band", "quintile")
    )


def rates_by_residence(*, verbose: bool = True) -> pl.DataFrame:
    """One row per survey × age band × residence (``urban`` 1 or 0): ten-year rate per 1,000
    and its 95% interval."""
    meta = surveys(verbose=verbose).select("survey_id", "iso3", "year")
    rows = []
    for r in _fetch(verbose, "residence", RESIDENCE_FILE)["Data"]:
        u = RESIDENCE_LABELS.get(r["CharacteristicLabel"])
        band = INDICATORS.get(r["IndicatorId"])
        if u is None or band is None or r["CharacteristicCategory"] != "Residence":
            continue
        # The ten-year rows, as for wealth (STATcompiler marks the five-year ones preferred).
        if "Ten years" not in (r["ByVariableLabel"] or "Ten years"):
            continue
        rows.append(
            {
                "survey_id": r["SurveyId"],
                "band": band,
                "urban": u,
                "rate": _num(r["Value"]),
                "ci_low": _num(r["CILow"]),
                "ci_high": _num(r["CIHigh"]),
            }
        )
    df = pl.DataFrame(
        rows,
        schema={"survey_id": pl.String, "band": pl.String, "urban": pl.Int8,
                "rate": pl.Float64, "ci_low": pl.Float64, "ci_high": pl.Float64},
    )  # fmt: skip
    return (
        df.unique(["survey_id", "band", "urban"], keep="first", maintain_order=True)
        .join(meta, on="survey_id", how="inner")
        .sort("iso3", "year", "survey_id", "band", "urban")
    )
