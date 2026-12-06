"""Wealth gradients in child mortality, by country, from published DHS rates.

The gradient is a **relative index of inequality** (RII) on the log scale: the slope of log
mortality against the household's rank in its country (0 = poorest, 1 = richest), reversed so
that a positive value means poorer households lose more children. A quintile's rank is its
midpoint (0.1, 0.3, ..., 0.9), so ``log RR(quintile q) = g * (0.5 - (q - 0.5) / 5)`` and the
poorest-to-richest fifth ratio is ``exp(0.8 g)``.

Estimation, per age band (infant: under 1; child: 1 to 4):

1. **Each survey:** weighted least squares of log rate on quintile rank, weights from each
   rate's published 95% interval.
2. **Each country:** a random-effects mean of its surveys. The spread between a country's
   surveys beyond sampling error (the gradient changing over time) is estimated once, from
   all countries together.
3. **Shrinkage:** each country's estimate is pulled toward its region's mean in proportion to
   its uncertainty (empirical Bayes). Countries without a DHS survey take the region's mean,
   with the spread between countries as their uncertainty; regions with fewer than
   ``MIN_REGION`` surveyed countries use the mean over all countries.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import polars as pl

BANDS = ("infant", "child")
MIN_REGION = 3
Z95 = 1.959964


def rank_midpoint(q: int) -> float:
    return (q - 0.5) / 5


@dataclass(frozen=True)
class Estimate:
    g: float  # log RII
    var: float


def survey_slope(rate: list[float], low: list[float], high: list[float],
                 quintile: list[int]) -> Estimate | None:  # fmt: skip
    """Log RII from one survey's five rates (per 1,000) and their 95% intervals."""
    xs, ys, ws = [], [], []
    for r, lo, hi, q in zip(rate, low, high, quintile, strict=True):
        if r is None or lo is None or hi is None or r <= 0:
            continue
        se = max(hi - lo, 1.0) / (2 * Z95) / max(r, 0.5)  # delta method on the log scale
        xs.append(0.5 - rank_midpoint(q))
        ys.append(math.log(r))
        ws.append(1 / se**2)
    if len(xs) < 4:
        return None
    x, y, w = np.array(xs), np.array(ys), np.array(ws)
    xm = float(np.sum(w * x) / np.sum(w))
    ym = float(np.sum(w * y) / np.sum(w))
    sxx = float(np.sum(w * (x - xm) ** 2))
    g = float(np.sum(w * (x - xm) * (y - ym)) / sxx)
    return Estimate(g, 1 / sxx)


def _dl_tau2(groups: list[list[Estimate]]) -> float:
    """DerSimonian-Laird between-study variance, pooled over groups (each with its own mean)."""
    q_sum = df = denom = 0.0
    for est in groups:
        if len(est) < 2:
            continue
        w = np.array([1 / e.var for e in est])
        g = np.array([e.g for e in est])
        mean = float(np.sum(w * g) / np.sum(w))
        q_sum += float(np.sum(w * (g - mean) ** 2))
        df += len(est) - 1
        denom += float(np.sum(w) - np.sum(w**2) / np.sum(w))
    return max(0.0, (q_sum - df) / denom) if denom > 0 else 0.0


def _re_mean(est: list[Estimate], tau2: float) -> Estimate:
    w = np.array([1 / (e.var + tau2) for e in est])
    g = np.array([e.g for e in est])
    return Estimate(float(np.sum(w * g) / np.sum(w)), float(1 / np.sum(w)))


def survey_slopes(rates: pl.DataFrame) -> pl.DataFrame:
    """One row per survey × band: iso3, year, g, var."""
    rows = []
    for (sid, band), sub in rates.group_by(["survey_id", "band"], maintain_order=True):
        est = survey_slope(sub["rate"].to_list(), sub["ci_low"].to_list(),
                           sub["ci_high"].to_list(), sub["quintile"].to_list())  # fmt: skip
        if est is not None:
            rows.append({"survey_id": sid, "band": band, "iso3": sub["iso3"][0],
                         "year": sub["year"][0], "g": est.g, "var": est.var})  # fmt: skip
    return pl.DataFrame(rows).sort("iso3", "year", "band")


def country_gradients(slopes: pl.DataFrame, regions: dict[str, str],
                      countries: list[str]) -> tuple[pl.DataFrame, dict[str, object]]:  # fmt: skip
    """Shrunken log RII and its SD for every country in ``countries``, per band.

    Returns the table (iso3, band, g, sd, basis, n_surveys) and a report.
    """
    rows = []
    report: dict[str, object] = {}
    for band in BANDS:
        sub = slopes.filter(pl.col("band") == band)
        by_country: dict[str, list[Estimate]] = {}
        for r in sub.iter_rows(named=True):
            by_country.setdefault(r["iso3"], []).append(Estimate(r["g"], r["var"]))
        tau_w2 = _dl_tau2(list(by_country.values()))
        country = {c: _re_mean(e, tau_w2) for c, e in by_country.items()}
        tau_b2 = _dl_tau2([list(country.values())])
        overall = _re_mean(list(country.values()), tau_b2)

        region_mean: dict[str, Estimate] = {}
        for reg in set(regions.values()):
            members = [e for c, e in country.items() if regions.get(c) == reg]
            if len(members) >= MIN_REGION:
                region_mean[reg] = _re_mean(members, tau_b2)

        for iso3 in countries:
            prior = region_mean.get(regions.get(iso3, ""), overall)
            if iso3 in country:
                e = country[iso3]
                if tau_b2 > 0:
                    prec = 1 / e.var + 1 / tau_b2
                    g = (e.g / e.var + prior.g / tau_b2) / prec
                    var = 1 / prec
                else:
                    g, var = prior.g, prior.var
                basis = "country"
            else:
                g, var = prior.g, tau_b2 + prior.var
                basis = "region" if prior is not overall else "pooled"
            rows.append({"iso3": iso3, "band": band, "g": g, "sd": math.sqrt(var),
                         "basis": basis, "n_surveys": len(by_country.get(iso3, []))})  # fmt: skip
        report[band] = {
            "surveys": sub.height,
            "countries": len(country),
            "tau_within_sd": math.sqrt(tau_w2),
            "tau_between_sd": math.sqrt(tau_b2),
            "overall_g": overall.g,
            "overall_poorest_to_richest": math.exp(0.8 * overall.g),
            "region_g": {k: v.g for k, v in sorted(region_mean.items())},
        }
    return pl.DataFrame(rows), report
