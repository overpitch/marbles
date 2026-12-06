"""`marbles-pipeline fertility`: how many children the people of a birth cohort have.

**Cohort mean (WPP).** A woman born in year c is aged a in year c + a, so her birth cohort's
completed fertility is the sum of WPP's age-specific rates along that diagonal: the rate of her
5-year age group in year c + a, for every single age a from 10 to 54. Years from 2024 are WPP's
medium-variant projections. The age profile (the share of the cohort's births in each 5-year age
group) comes from the same diagonal.

**Margin.** For the projected years WPP publishes the bounds of an 80% interval; the cohort sums
along the lower and upper bounds give an 80% interval for the cohort mean (taking a cohort's
years as moving together, which widens it). For the estimated years the log-scale margin is
assumed (``FERTILITY_LOG_SD``), by the year the cohort is aged 30.

**Schooling.** WIC2023 projects fertility by the mother's level of schooling. Its 2020-2025 base
period gives, for each country, total fertility at each level relative to lower secondary; the
engine scales the cohort mean by these ratios, renormalized over the cohort's own schooling
shares so the cohort's mean is unchanged. The ratios are held for all cohorts (assumed).

**Shape.** The distribution of the number of children is modelled through parity progression
ratios: PPR_k, the share of women with k children who go on to have another. For the women aged
45-49 in 366 DHS surveys (published STATcompiler tables), logit PPR_k is close to linear in the log
of their mean, separately for k = 0..9; the fitted lines give a distribution for any mean, and a
common logit shift makes its mean match exactly. Beyond 9 children the ratio for 9 is held
(a geometric tail).

Writes ``data/interim/fertility/fertility.json`` and ``report.json``.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from ..paths import INTERIM_DIR
from ..uncertainty import FERTILITY_LOG_SD
from . import inputs

OUT_DIR = INTERIM_DIR / "fertility"
TABLE = OUT_DIR / "fertility.json"
WPP_FIRST, WPP_LAST, LAST_ESTIMATE = 1950, 2100, 2023
GROUPS = list(range(inputs.MIN_AGE, inputs.MAX_AGE + 1, 5))  # 10, 15, ..., 50
REF_LEVEL = 3  # lower secondary
MAX_PARITY = 10  # PPRs fitted for 0..9; the tail holds PPR_9
Z80 = 1.2815515655446004
MID_AGE = 30
MIN_REGION = 3


def _diagonal(rates: np.ndarray, birth_year: int) -> np.ndarray:
    """Births per woman by 5-year age group along a cohort's diagonal. `rates` is
    [year - WPP_FIRST, group]."""
    out = np.zeros(len(GROUPS))
    for a in range(inputs.MIN_AGE, inputs.MAX_AGE + 1):
        y = min(max(birth_year + a, WPP_FIRST), WPP_LAST)
        g = (a - inputs.MIN_AGE) // 5
        out[g] += rates[y - WPP_FIRST, g]
    return out


def _rates(asfr: pl.DataFrame, iso3: str, variant: str, medium: np.ndarray | None) -> np.ndarray:
    rows = asfr.filter((pl.col("iso3") == iso3) & (pl.col("variant") == variant))
    m = np.zeros((WPP_LAST - WPP_FIRST + 1, len(GROUPS))) if medium is None else medium.copy()
    for year, age, rate in rows.select("year", "age", "asfr").iter_rows():
        m[year - WPP_FIRST, GROUPS.index(age)] = rate
    return m


def cohort_fertility(asfr: pl.DataFrame, years: range) -> dict[str, dict[str, Any]]:
    """Per country: mean (births per woman, medium), lower/upper (80% bounds), profile (share
    of births by age group), projected (share of births in projected years), by birth year."""
    out: dict[str, dict[str, Any]] = {}
    for iso3 in asfr["iso3"].unique().sort().to_list():
        med = _rates(asfr, iso3, "medium", None)
        lo, hi = _rates(asfr, iso3, "lower", med), _rates(asfr, iso3, "upper", med)
        est = med.copy()
        est[LAST_ESTIMATE + 1 - WPP_FIRST :] = 0.0
        rec: dict[str, list[Any]] = {k: [] for k in ("mean", "lower", "upper", "profile",
                                                     "projected")}  # fmt: skip
        for c in years:
            d = _diagonal(med, c)
            total = float(d.sum())
            rec["mean"].append(total)
            rec["lower"].append(float(_diagonal(lo, c).sum()))
            rec["upper"].append(float(_diagonal(hi, c).sum()))
            rec["profile"].append([float(x / total) for x in d])
            rec["projected"].append(1.0 - float(_diagonal(est, c).sum()) / total)
        out[iso3] = rec
    return out


def log_sd(mean: float, lower: float, upper: float, projected: float, birth_year: int) -> float:
    """Log-scale SD of a cohort mean: the assumed margin on its estimated years, and WPP's 80%
    interval on its projected years, in quadrature."""
    est = (1.0 - projected) * FERTILITY_LOG_SD.sd(min(birth_year + MID_AGE, LAST_ESTIMATE))
    proj = math.log(upper / lower) / (2 * Z80) if lower > 0 and upper > lower else 0.0
    return math.sqrt(est**2 + proj**2)


# --- shape: parity progression ratios -----------------------------------------------------


def _logistic(x: np.ndarray) -> np.ndarray:
    return np.asarray(1.0 / (1.0 + np.exp(-x)), dtype=float)


def distribution_mean(ppr: np.ndarray) -> float:
    """Mean number of children for PPR_0..PPR_9, with PPR_9 held beyond 9."""
    s, total = 1.0, 0.0
    for q in ppr:
        s *= float(q)
        total += s
    q = float(ppr[-1])
    return total + s * q / (1.0 - q)


def pprs(a: np.ndarray, b: np.ndarray, mean: float, p0_shift: float = 0.0) -> np.ndarray:
    """PPR_0..PPR_9 for a target mean: the fitted lines at log(mean), plus a common logit shift
    found by bisection so the distribution's mean equals `mean`."""
    base = a + b * math.log(mean)
    base[0] += p0_shift
    lo, hi = -30.0, 30.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if distribution_mean(_logistic(base + mid)) < mean:
            lo = mid
        else:
            hi = mid
    return _logistic(base + 0.5 * (lo + hi))


def parity_shares(ppr: np.ndarray, top: int = 12) -> np.ndarray:
    """P(N = k) for k = 0..top-1, and P(N >= top) last."""
    out, s = [], 1.0
    for k in range(top):
        q = float(ppr[min(k, len(ppr) - 1)])
        out.append(s * (1 - q))
        s *= q
    return np.array([*out, s])


def fit_pprs(dist: pl.DataFrame) -> dict[str, Any]:
    """Per k = 0..9: logit PPR_k = a_k + b_k log(mean), OLS over surveys where PPR_k is defined."""
    p = dist.select([f"p{k}" for k in range(MAX_PARITY + 1)]).to_numpy()
    lm = np.log(dist["mean"].to_numpy())
    beyond = 1.0 - np.cumsum(p, axis=1)  # P(N > k)
    at_least = np.hstack([np.ones((len(p), 1)), beyond[:, :-1]])  # P(N >= k)
    a, b, sd, n = [], [], [], []
    for k in range(MAX_PARITY):
        ok = at_least[:, k] > 1e-3
        q = beyond[ok, k] / at_least[ok, k]
        ok2 = (q > 1e-4) & (q < 1 - 1e-4)
        y = np.log(q[ok2] / (1 - q[ok2]))
        x = np.c_[np.ones(ok2.sum()), lm[ok][ok2]]
        coef, *_ = np.linalg.lstsq(x, y, rcond=None)
        resid = y - x @ coef
        a.append(float(coef[0]))
        b.append(float(coef[1]))
        sd.append(float(resid.std(ddof=2)))
        n.append(int(ok2.sum()))
    return {"a": a, "b": b, "residualSd": sd, "surveys": n}


def _check_fit(dist: pl.DataFrame, fit: dict[str, Any]) -> dict[str, Any]:
    a, b = np.array(fit["a"]), np.array(fit["b"])
    errs: dict[str, list[float]] = {"p0": [], "p2": [], "p10plus": []}
    for row in dist.iter_rows(named=True):
        sh = parity_shares(pprs(a, b, row["mean"]), top=MAX_PARITY)
        errs["p0"].append(sh[0] - row["p0"])
        errs["p2"].append(sh[2] - row["p2"])
        errs["p10plus"].append(sh[-1] - row["p10"])
    return {k: {"bias": round(float(np.mean(v)), 4), "rmse": round(float(np.sqrt(np.mean(
        np.square(v)))), 4)} for k, v in errs.items()}  # fmt: skip


# --- schooling gradient ---------------------------------------------------------------------


def log_relative(tfr: pl.DataFrame) -> dict[str, list[float]]:
    """Per country: log of total fertility at each level relative to lower secondary."""
    out: dict[str, list[float]] = {}
    for (iso3,), rows in tfr.group_by(["iso3"], maintain_order=True):
        v = dict(zip(rows["level"].to_list(), rows["tfr"].to_list(), strict=True))
        if len(v) != 6 or min(v.values()) <= 0:
            continue
        out[str(iso3)] = [round(math.log(v[k] / v[REF_LEVEL]), 4) for k in range(6)]
    return out


def build(start: int = 1950, end: int = 2026) -> list[Path]:
    from ..build import load_indicators
    from ..wealth.inputs import load_lineup
    from .statcompiler import parity_distributions

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    years = range(start, end + 1)
    countries = sorted(load_indicators(1950, 1950)["iso3"].unique().to_list())
    regions = dict(load_lineup().select("iso3", "region").unique().iter_rows())
    cohorts = cohort_fertility(inputs.wpp_asfr(), years)
    rel = log_relative(inputs.wic_tfr_by_level())
    dist = parity_distributions(verbose=False)
    fit = fit_pprs(dist)

    by_region: dict[str, list[str]] = {}
    for iso3 in rel:
        by_region.setdefault(regions.get(iso3, ""), []).append(iso3)
    table: dict[str, Any] = {}
    borrowed, missing = [], []
    for iso3 in countries:
        if iso3 not in cohorts:
            missing.append(iso3)
            continue
        c = cohorts[iso3]
        if iso3 in rel:
            r, basis = rel[iso3], "country"
        else:
            members = by_region.get(regions.get(iso3, ""), [])
            if len(members) < MIN_REGION:
                members = list(rel)
            r = [round(sum(rel[m][k] for m in members) / len(members), 4) for k in range(6)]
            basis = "region"
            borrowed.append(iso3)
        table[iso3] = {
            "mean": [round(x, 4) for x in c["mean"]],
            "logSd": [
                round(log_sd(m, lo, hi, p, y), 4)
                for y, m, lo, hi, p in zip(
                    years, c["mean"], c["lower"], c["upper"], c["projected"], strict=True
                )
            ],  # fmt: skip
            "profile": [[round(x, 5) for x in row] for row in c["profile"]],
            "projected": [round(x, 4) for x in c["projected"]],
            "logRelative": r,
            "relativeBasis": basis,
        }
    if missing:
        raise ValueError(f"no WPP fertility for {missing}")

    TABLE.write_text(json.dumps({
        "start": start, "end": end, "minAge": inputs.MIN_AGE, "lastEstimate": LAST_ESTIMATE,
        "ppr": {"a": [round(x, 4) for x in fit["a"]], "b": [round(x, 4) for x in fit["b"]],
                "p0Sd": round(fit["residualSd"][0], 3)},
        "countries": table,
    }))  # fmt: skip
    report = {
        "countries": len(table),
        "relative_from_region": borrowed,
        "surveys": dist.height,
        "survey_countries": dist["iso3"].n_unique(),
        "survey_mean_range": [float(dist["mean"].min()), float(dist["mean"].max())],  # type: ignore[arg-type]
        "ppr_fit": fit,
        "fit_check": _check_fit(dist, fit),
        "examples": {
            iso3: {
                "mean_1950": table[iso3]["mean"][1950 - start],
                "mean_1975": table[iso3]["mean"][1975 - start],
                "mean_2000": table[iso3]["mean"][2000 - start],
                "logSd_1950": table[iso3]["logSd"][1950 - start],
                "logSd_2000": table[iso3]["logSd"][2000 - start],
                "logRelative": table[iso3]["logRelative"],
            }
            for iso3 in ("IND", "NGA", "USA", "BRA", "CHN", "KOR", "NER")
            if iso3 in table
        },
    }
    rep = OUT_DIR / "report.json"
    rep.write_text(json.dumps(report, indent=1))
    return [TABLE, rep]
