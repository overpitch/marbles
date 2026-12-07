"""Births by household wealth: the fertility gradient across a country's wealth fifths.

Every DHS survey report tabulates the total fertility rate for the three years before the
survey by household wealth quintile (quintiles of the household population). These are published
aggregates (STATcompiler), public under the DHS Program's terms of use.

Per survey, the gradient is the slope ``beta`` of log TFR on the fifth's centred rank (+0.4 for
the poorest fifth, -0.4 for the richest), as for the mortality gradients: births in fifth q are
in proportion to ``exp(beta * c_q)``, women of childbearing age taken as spread evenly over the
fifths. Across surveys the slope is a smooth function of the survey's TFR (about 0.55 at a TFR of
1.5, 0.9 near 3, 0.75 at 6), read for every
country and year at WPP's TFR; a country with surveys keeps its own offset from the curve, shrunk
toward zero by the number of surveys.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import polars as pl

from ..fetch import fetch_url, load_lock, save_lock, source_dir
from ..geo.dhs_regions import API, SOURCE_ID, surveys

SOURCE = "dhs-statcompiler-tfr"
INDICATOR = "FE_FRTR_W_TFR"
QUINTILE_LABELS = {"Lowest": 1, "Second": 2, "Middle": 3, "Fourth": 4, "Highest": 5}
FILE = "tfr_by_wealth.json"
CENTRED = [0.4, 0.2, 0.0, -0.2, -0.4]
#: Slopes are kept within these bounds (no surveyed country has a slope outside them).
BETA_BOUNDS = (0.0, 3.0)
#: Surveys' worth of evidence at which a country's own offset counts half.
SHRINK_SURVEYS = 1.0
#: Kernel bandwidth on log TFR.
BANDWIDTH = 0.2


def _fetch(verbose: bool) -> Any:
    lock = load_lock()
    fields = "SurveyId,IndicatorId,CharacteristicCategory,CharacteristicLabel,Value,IsPreferred"
    url = (
        f"{API}/data?f=json&indicatorIds={INDICATOR}&breakdown=all"
        f"&characteristicCategory=wealth%20quintile&perpage=10000&returnFields={fields}"
    )
    try:
        path = fetch_url(f"{SOURCE_ID}/{FILE}", url, source_dir(SOURCE_ID) / FILE, lock,
                         verbose=verbose)  # fmt: skip
    finally:
        save_lock(lock)
    data = json.loads(path.read_text())
    if int(data.get("TotalPages") or 1) > 1:
        raise RuntimeError(f"{FILE}: more than one page; raise perpage")
    return data


def _num(v: Any) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) and x > 0 else None


def slope(tfr: list[float]) -> float:
    """OLS slope of log TFR on the centred rank of the five fifths (poorest first)."""
    y = np.log(np.asarray(tfr, dtype=float))
    x = np.asarray(CENTRED)
    return float(np.sum(x * (y - y.mean())) / np.sum(x * x))


def survey_slopes(*, verbose: bool = True) -> pl.DataFrame:
    """One row per survey with all five quintiles: survey_id, iso3, year, beta, tfr (mean of
    the fifths)."""
    meta = surveys(verbose=verbose).select("survey_id", "iso3", "year")
    by: dict[str, dict[int, float]] = {}
    for r in _fetch(verbose)["Data"]:
        q = QUINTILE_LABELS.get(r["CharacteristicLabel"])
        v = _num(r["Value"])
        if q is None or v is None or r["CharacteristicCategory"] != "Wealth quintile":
            continue
        if r.get("IsPreferred") in (0, "0", False):
            continue
        by.setdefault(r["SurveyId"], {})[q] = v
    rows = [
        {"survey_id": s, "beta": slope([qs[q] for q in range(1, 6)]),
         "tfr_q": float(np.mean([qs[q] for q in range(1, 6)]))}
        for s, qs in by.items()
        if len(qs) == 5
    ]  # fmt: skip
    df = pl.DataFrame(rows, schema={"survey_id": pl.String, "beta": pl.Float64,
                                    "tfr_q": pl.Float64})  # fmt: skip
    return df.join(meta, on="survey_id", how="inner").sort("iso3", "year")


@dataclass
class GradientFit:
    """beta as a smooth function of log TFR (a Gaussian-kernel mean over the surveys), with each
    surveyed country's shrunk offset from it."""

    log_tfr: list[float]
    betas: list[float]
    resid_sd: float
    offsets: dict[str, float]
    surveys: dict[str, int]

    def curve(self, tfr: float) -> float:
        x = math.log(max(tfr, 0.5))
        w = [math.exp(-0.5 * ((x - xi) / BANDWIDTH) ** 2) for xi in self.log_tfr]
        return sum(wi * b for wi, b in zip(w, self.betas, strict=True)) / sum(w)

    def beta(self, iso3: str, tfr: float) -> float:
        lo, hi = BETA_BOUNDS
        return min(hi, max(lo, self.curve(tfr) + self.offsets.get(iso3, 0.0)))

    def sd(self, iso3: str) -> float:
        """Uncertainty of a country's slope: the spread of surveys around the curve, narrowed
        by the country's own surveys."""
        return self.resid_sd / math.sqrt(1.0 + self.surveys.get(iso3, 0))


def fit_gradient(slopes: pl.DataFrame) -> GradientFit:
    """Fits beta on the log of each survey's own TFR (the mean over its fifths)."""
    if slopes.height < 10:
        raise RuntimeError(f"fertility by wealth: only {slopes.height} surveys")
    log_tfr = [math.log(t) for t in slopes["tfr_q"].to_list()]
    betas = slopes["beta"].to_list()
    fit = GradientFit(log_tfr, betas, 0.0, {}, {})
    resid: dict[str, list[float]] = {}
    for iso3, b, t in slopes.select("iso3", "beta", "tfr_q").iter_rows():
        resid.setdefault(iso3, []).append(b - fit.curve(t))
    flat = [e for es in resid.values() for e in es]
    fit.resid_sd = float(np.std(flat, ddof=1))
    fit.offsets = {c: float(np.mean(es)) * len(es) / (len(es) + SHRINK_SURVEYS)
                   for c, es in resid.items()}  # fmt: skip
    fit.surveys = {c: len(es) for c, es in resid.items()}
    return fit


def births_by_wealth(tfr: pl.DataFrame, *, verbose: bool = True) -> dict[str, dict[str, Any]]:
    """Per country: the slope for every year of ``tfr`` (columns iso3, year, tfr, sorted), its
    SD, and whether the country has surveys of its own ("country") or reads the curve
    ("pooled")."""
    fit = fit_gradient(survey_slopes(verbose=verbose))
    out: dict[str, dict[str, Any]] = {}
    for (iso3,), g in tfr.sort("iso3", "year").group_by("iso3", maintain_order=True):
        out[iso3] = {
            "beta": [round(fit.beta(iso3, t), 4) for t in g["tfr"].to_list()],
            "betaSd": round(fit.sd(iso3), 4),
            "basis": "country" if iso3 in fit.surveys else "pooled",
        }
    return out
