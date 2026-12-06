"""Published distributions of children ever born, from the DHS Program API.

Every DHS survey report tabulates women by the number of children they have ever had (0 to 9,
and 10 or more) by 5-year age group. The 45-49 group has, for practical purposes, finished
childbearing. These are published aggregates (STATcompiler), public under the DHS Program's
terms of use.
"""

from __future__ import annotations

import json
import math
from typing import Any

import polars as pl

from ..fetch import fetch_url, load_lock, save_lock, source_dir
from ..geo.dhs_regions import API, SOURCE_ID, surveys

PARITY_IDS = [f"FE_CEBA_W_CH{k}" for k in range(10)] + ["FE_CEBA_W_C10"]
MEAN_ID, UNWEIGHTED_ID = "FE_CEBA_W_MNC", "FE_CEBA_W_UNW"
AGE_GROUP = "45-49"
FILE = "children_ever_born_{page}.json"


def _fetch(verbose: bool) -> list[dict[str, Any]]:
    lock = load_lock()
    fields = "SurveyId,IndicatorId,CharacteristicCategory,CharacteristicLabel,Value,IsPreferred"
    ids = ",".join([*PARITY_IDS, MEAN_ID, UNWEIGHTED_ID])
    rows: list[dict[str, Any]] = []
    page = 1
    try:
        while True:
            url = (f"{API}/data?f=json&indicatorIds={ids}&breakdown=all"
                   f"&characteristicCategory=age%20(5-year%20groups)&perpage=5000&page={page}"
                   f"&returnFields={fields}")  # fmt: skip
            name = FILE.format(page=page)
            path = fetch_url(f"{SOURCE_ID}/{name}", url, source_dir(SOURCE_ID) / name, lock,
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


def parity_distributions(*, verbose: bool = True) -> pl.DataFrame:
    """One row per survey: iso3, year, mean, n (unweighted women 45-49), p0..p10 (shares, the
    last for 10 or more), for surveys with a complete distribution."""
    meta = {r["survey_id"]: r for r in surveys(verbose=verbose).iter_rows(named=True)}
    by: dict[str, dict[str, float]] = {}
    for r in _fetch(verbose):
        if r["CharacteristicLabel"] != AGE_GROUP:
            continue
        v = _num(r["Value"])
        if v is not None:
            by.setdefault(r["SurveyId"], {})[r["IndicatorId"]] = v
    out = []
    for sid, vals in sorted(by.items()):
        if sid not in meta or not all(i in vals for i in [*PARITY_IDS, MEAN_ID]):
            continue
        p = [vals[i] / 100 for i in PARITY_IDS]
        tot = sum(p)
        if not 0.97 < tot < 1.03:
            continue
        out.append({"survey_id": sid, "iso3": meta[sid]["iso3"], "year": meta[sid]["year"],
                    "mean": vals[MEAN_ID], "n": vals.get(UNWEIGHTED_ID, 0.0),
                    **{f"p{k}": x / tot for k, x in enumerate(p)}})  # fmt: skip
    return pl.DataFrame(out)
