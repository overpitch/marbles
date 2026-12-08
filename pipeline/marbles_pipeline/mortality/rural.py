"""Under-5 deaths in the countryside, net of household wealth, from published DHS rates.

Every DHS report tabulates infant and child mortality by wealth quintile and by urban or rural
residence, and the share of the urban and of the rural population in each wealth quintile. With
the model

    rate(q, rural) = exp(a + beta * c_q + rho * rural),

c_q the quintile's centred rank (+0.4 for the poorest, -0.4 for the richest), the five rates by
quintile and the two by residence are mixtures over the other variable:

    rate_q     = exp(a + beta * c_q) * (P(urban | q) + P(rural | q) * exp(rho))
    rate_urban = exp(a) * sum_q P(q | urban) * exp(beta * c_q)
    rate_rural = exp(a + rho) * sum_q P(q | rural) * exp(beta * c_q)

so ``beta`` (the wealth gradient net of residence, log RII) and ``rho`` (the log rate ratio of
rural to urban at the same wealth) are fitted to the seven published rates by weighted least
squares on the log scale, weights from each rate's 95% interval. P(q | urban) and P(q | rural)
are the published shares; the urban share of the population is the one that makes each national
quintile a fifth.

The seven rates describe the same births twice, so the weights overstate the evidence; the
spread between surveys (random effects, ``gradients.country_gradients``) takes the place of the
sampling error where it matters. Countries are then pooled and shrunk as for the wealth gradient.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import polars as pl

from .gradients import BANDS, Z95

CENTRED = np.array([0.4, 0.2, 0.0, -0.2, -0.4])
ITERATIONS = 50
MIN_SPREAD = 0.05  # urban and rural wealth mixes must differ this much (sum of |differences|)


@dataclass(frozen=True)
class SurveyFit:
    beta: float
    beta_var: float
    rho: float
    rho_var: float


def _log_se(rate: float, low: float | None, high: float | None) -> float:
    if low is None or high is None:
        return 0.5
    return max(high - low, 1.0) / (2 * Z95) / max(rate, 0.5)


def urban_fraction(urban: list[float], rural: list[float]) -> float:
    """Share of the population in urban areas that makes every national quintile a fifth."""
    u, r = np.asarray(urban), np.asarray(rural)
    d = u - r
    pi = float(np.sum((0.2 - r) * d) / np.sum(d * d))
    return min(0.99, max(0.01, pi))


def _predict(theta: np.ndarray, p_urban_q: np.ndarray, urban: np.ndarray,
             rural: np.ndarray) -> np.ndarray:  # fmt: skip
    a, beta, rho = theta
    by_q = a + beta * CENTRED + np.log(p_urban_q + (1 - p_urban_q) * math.exp(rho))
    w = np.exp(beta * CENTRED)
    by_u = np.array([a + math.log(float(urban @ w)), a + rho + math.log(float(rural @ w))])
    return np.concatenate([by_q, by_u])


def fit_survey(
    by_q: list[tuple[float, float | None, float | None]],
    by_u: list[tuple[float, float | None, float | None]],
    urban: list[float],
    rural: list[float],
) -> SurveyFit | None:
    """beta and rho for one survey and age band. ``by_q`` the five rates by quintile (poorest
    first) and ``by_u`` the urban then rural rate, each as (rate, low, high) per 1,000;
    ``urban``/``rural`` the shares of each population in the five quintiles."""
    rates = [r for r, _, _ in by_q + by_u]
    if any(r is None or r <= 0 for r in rates):
        return None
    u, r = np.asarray(urban), np.asarray(rural)
    if float(np.abs(u - r).sum()) < MIN_SPREAD:
        return None
    pi = urban_fraction(urban, rural)
    p_urban_q = pi * u / (pi * u + (1 - pi) * r)
    y = np.log(np.asarray(rates, dtype=float))
    w = np.array([1 / _log_se(*x) ** 2 for x in by_q + by_u])
    theta = np.array([float(y.mean()), 0.0, 0.0])
    eps = 1e-6
    for _ in range(ITERATIONS):
        f = _predict(theta, p_urban_q, u, r)
        jac = np.empty((7, 3))
        for k in range(3):
            step = np.zeros(3)
            step[k] = eps
            jac[:, k] = (_predict(theta + step, p_urban_q, u, r) - f) / eps
        jtw = jac.T * w
        info = jtw @ jac
        delta = np.linalg.solve(info, jtw @ (y - f))
        theta = theta + delta
        if float(np.max(np.abs(delta))) < 1e-9:
            break
    if not np.all(np.isfinite(theta)) or abs(theta[1]) > 10 or abs(theta[2]) > 5:
        return None
    cov = np.linalg.inv(info)
    return SurveyFit(float(theta[1]), float(cov[1, 1]), float(theta[2]), float(cov[2, 2]))


def survey_fits(by_wealth: pl.DataFrame, by_residence: pl.DataFrame,
                mixes: pl.DataFrame) -> pl.DataFrame:  # fmt: skip
    """One row per survey × band with all seven rates and the wealth mixes: survey_id, band,
    iso3, year, beta, beta_var, rho, rho_var."""
    mix = {r["survey_id"]: r for r in mixes.iter_rows(named=True)}
    res: dict[tuple[str, str], dict[int, tuple[float, float | None, float | None]]] = {}
    for r in by_residence.iter_rows(named=True):
        res.setdefault((r["survey_id"], r["band"]), {})[r["urban"]] = (
            r["rate"], r["ci_low"], r["ci_high"])  # fmt: skip
    rows = []
    for (sid, band), sub in by_wealth.group_by(["survey_id", "band"], maintain_order=True):
        if sid not in mix or (sid, band) not in res or sub.height != 5:
            continue
        ru = res[(sid, band)]
        if set(ru) != {0, 1}:
            continue
        sub = sub.sort("quintile")
        by_q = list(zip(sub["rate"].to_list(), sub["ci_low"].to_list(),
                        sub["ci_high"].to_list(), strict=True))  # fmt: skip
        fit = fit_survey(by_q, [ru[1], ru[0]], mix[sid]["urban"], mix[sid]["rural"])
        if fit is None:
            continue
        rows.append({"survey_id": sid, "band": band, "iso3": sub["iso3"][0],
                     "year": sub["year"][0], "beta": fit.beta, "beta_var": fit.beta_var,
                     "rho": fit.rho, "rho_var": fit.rho_var})  # fmt: skip
    return pl.DataFrame(rows).sort("iso3", "year", "band")


def as_slopes(fits: pl.DataFrame, which: str) -> pl.DataFrame:
    """The fits of ``which`` (beta or rho) in the shape ``country_gradients`` reads."""
    return fits.select(
        "survey_id", "band", "iso3", "year",
        pl.col(which).alias("g"), pl.col(f"{which}_var").alias("var"),
    ).filter(pl.col("band").is_in(BANDS))  # fmt: skip
