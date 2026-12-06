"""`marbles-pipeline schooling`: the schooling a birth cohort completes, and how strongly a
child's schooling follows the parents'.

**Cohort shares (WCDE).** For birth year c, the shares of the six levels are those of residents
aged 30-34 in year c + 32 (the middle of that age group), interpolated linearly between the
5-yearly WCDE years. Births 1950-1988 read the reconstruction (1982-2020); later births read the
SSP2 projection. Places WCDE does not cover take the mean of their region's countries.

**Persistence (GDIM).** For each economy and 10-year cohort, GDIM gives the joint distribution of
the higher parent's and the child's completed level (five levels). A polychoric correlation is
fitted to it: the correlation of two standard normal "positions" that, cut at the thresholds
implied by the two generations' shares, reproduce the table. Ties (most parents in one level, as
in many countries for the 1950s cohorts) are handled by the thresholds, so the correlation does
not shrink toward zero where nearly all parents had no schooling, as rank measures with random
tie-breaking do. Standard errors come from the likelihood's curvature over GDIM's sample size,
doubled in variance for clustered sampling (assumed).

The correlation is interpolated between cohort midpoints (1945, ..., 1985), held before and
after, with an assumed extra margin after 1985 that grows by 0.005 a year to 0.1. Economies
without GDIM take their region's mean, with the spread between the region's countries as the
margin (the pooled mean and spread where the region has fewer than ``MIN_REGION`` countries).

Writes ``data/interim/schooling/schooling.json`` and ``report.json``.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
import polars as pl

from ..paths import INTERIM_DIR
from . import inputs

OUT_DIR = INTERIM_DIR / "schooling"
TABLE = OUT_DIR / "schooling.json"
READ_OFFSET = 32  # birth year + 32 = middle of ages 30-34
BASE_YEAR = 2020  # WCDE's base year: later years are projections
FIRST_PROJECTED = BASE_YEAR - READ_OFFSET + 1  # 1989
COHORT_MID = 5  # GDIM decade cohort c covers births c..c+9
DESIGN_EFFECT = 2.0
EXTRA_SD_PER_YEAR, EXTRA_SD_MAX = 0.005, 0.1
MIN_REGION = 3
RHO_MIN, RHO_MAX = -0.2, 0.97

_N = NormalDist()
_GL_X, _GL_W = np.polynomial.legendre.leggauss(48)
_erf = np.vectorize(math.erf)


def _phi_cdf(x: np.ndarray) -> np.ndarray:
    return np.asarray(0.5 * (1.0 + _erf(x / math.sqrt(2.0))), dtype=float)


def _thresholds(shares: np.ndarray) -> np.ndarray:
    """Cut points on the standard normal scale, with ±8 standing in for ±infinity."""
    cum = np.clip(np.cumsum(shares)[:-1], 1e-12, 1 - 1e-12)
    inner = [_N.inv_cdf(float(c)) for c in cum]
    return np.array([-8.0, *inner, 8.0])


def cell_probs(tp: np.ndarray, tc: np.ndarray, rho: float) -> np.ndarray:
    """P(parent position in band j, child position in band k) for a bivariate normal."""
    s = math.sqrt(1 - rho * rho)
    out = np.zeros((len(tp) - 1, len(tc) - 1))
    for j in range(len(tp) - 1):
        lo, hi = tp[j], tp[j + 1]
        x = 0.5 * (hi - lo) * _GL_X + 0.5 * (hi + lo)
        w = 0.5 * (hi - lo) * _GL_W * np.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)
        cdf = _phi_cdf((tc[None, :] - rho * x[:, None]) / s)  # [node, threshold]
        out[j] = w @ np.diff(cdf, axis=1)
    return np.clip(out, 1e-15, None)


def polychoric(joint: np.ndarray, n: float) -> tuple[float, float]:
    """Polychoric correlation of a contingency table (rows: parents) and its standard error."""
    joint = joint / joint.sum()
    rows, cols = joint.sum(1) > 0, joint.sum(0) > 0
    joint = joint[np.ix_(rows, cols)]
    if joint.shape[0] < 2 or joint.shape[1] < 2:
        raise ValueError("needs at least two levels in each generation")
    tp, tc = _thresholds(joint.sum(1)), _thresholds(joint.sum(0))

    def loglik(r: float) -> float:
        return float(n * np.sum(joint * np.log(cell_probs(tp, tc, r))))

    # Golden-section search for the maximum.
    a, b = RHO_MIN, RHO_MAX
    g = (math.sqrt(5) - 1) / 2
    c, d = b - g * (b - a), a + g * (b - a)
    fc, fd = loglik(c), loglik(d)
    while b - a > 1e-5:
        if fc > fd:
            b, d, fd = d, c, fc
            c = b - g * (b - a)
            fc = loglik(c)
        else:
            a, c, fc = c, d, fd
            d = a + g * (b - a)
            fd = loglik(d)
    rho = (a + b) / 2
    h = 1e-3
    lo, hi = max(RHO_MIN, rho - h), min(RHO_MAX, rho + h)
    mid = (lo + hi) / 2
    curv = (loglik(hi) - 2 * loglik(mid) + loglik(lo)) / ((hi - lo) / 2) ** 2
    se = math.sqrt(DESIGN_EFFECT / -curv) if curv < 0 else 0.2
    return rho, se


def gdim_correlations(g: pl.DataFrame) -> pl.DataFrame:
    """iso3, cohort, rho, se for every GDIM row with a usable table."""
    out = []
    for r in g.iter_rows(named=True):
        p = np.array([r[f"P{j}"] or 0.0 for j in range(1, 6)])
        tm = np.array([[r[f"tm{j}{k}"] or 0.0 for k in range(1, 6)] for j in range(1, 6)])
        joint = p[:, None] * tm
        if not r["obs"] or joint.sum() <= 0:
            continue
        try:
            rho, se = polychoric(joint, r["obs"])
        except ValueError:
            continue
        out.append({"iso3": r["iso3"], "cohort": r["cohort"], "rho": rho, "se": se})
    return pl.DataFrame(out)


def _interp(xs: list[float], ys: list[float], x: float) -> float:
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = next(k for k in range(1, len(xs)) if xs[k] >= x)
    f = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
    return ys[i - 1] + f * (ys[i] - ys[i - 1])


def rho_series(
    points: list[tuple[int, float, float]], years: range
) -> tuple[list[float], list[float]]:
    """Correlation and its SD per birth year from (cohort, rho, sd) points."""
    xs = [float(c + COHORT_MID) for c, _, _ in points]
    rhos, sds = [], []
    last = xs[-1]
    for y in years:
        rho = _interp(xs, [r for _, r, _ in points], y)
        sd = _interp(xs, [s for _, _, s in points], y)
        extra = min(EXTRA_SD_MAX, EXTRA_SD_PER_YEAR * max(0, y - last))
        rhos.append(round(rho, 4))
        sds.append(round(math.sqrt(sd * sd + extra * extra), 4))
    return rhos, sds


def _mean_sd(vals: list[float]) -> tuple[float, float]:
    m = sum(vals) / len(vals)
    sd = math.sqrt(sum((v - m) ** 2 for v in vals) / max(1, len(vals) - 1))
    return m, sd


def correlations(
    corr: pl.DataFrame, regions: dict[str, str], countries: list[str], years: range
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    by_country: dict[str, list[tuple[int, float, float]]] = {}
    for r in corr.sort("cohort").iter_rows(named=True):
        by_country.setdefault(r["iso3"], []).append((r["cohort"], r["rho"], r["se"]))
    cohorts = sorted(corr["cohort"].unique().to_list())

    def pooled(members: list[str]) -> list[tuple[int, float, float]]:
        pts = []
        for c in cohorts:
            vals = [r for iso in members for cc, r, _ in by_country[iso] if cc == c]
            if vals:
                m, sd = _mean_sd(vals)
                pts.append((c, m, sd))
        return pts

    overall = pooled(list(by_country))
    region_pts: dict[str, list[tuple[int, float, float]]] = {}
    for reg in set(regions.values()):
        members = [c for c in by_country if regions.get(c) == reg]
        if len(members) >= MIN_REGION:
            region_pts[reg] = pooled(members)
    out: dict[str, dict[str, Any]] = {}
    counts = {"country": 0, "region": 0, "pooled": 0}
    for iso3 in countries:
        if iso3 in by_country:
            pts, basis = by_country[iso3], "country"
        elif regions.get(iso3) in region_pts:
            pts, basis = region_pts[regions[iso3]], "region"
        else:
            pts, basis = overall, "pooled"
        rho, sd = rho_series(pts, years)
        out[iso3] = {"rho": rho, "rhoSd": sd, "rhoBasis": basis}
        counts[basis] += 1
    report = {
        "gdim_rows": corr.height,
        "gdim_countries": len(by_country),
        "rho_basis": counts,
        "pooled_rho_by_cohort": {str(c): round(r, 3) for c, r, _ in overall},
    }
    return out, report


def cohort_shares(
    wcde: pl.DataFrame, years: range
) -> tuple[dict[str, dict[str, list[list[float]]]], list[str]]:
    """iso3 → sex → [birth year][level] shares, read at age 30-34 in birth year + 32.

    Where WCDE has no reconstruction (only 2020 onward), cohorts read before 2020 use the 2020
    table at the age group the cohort had reached (attainment changes little after 30)."""
    grid: dict[tuple[str, str, int, int], list[float]] = {}
    for (iso3, sex, year, age), sub in wcde.group_by("iso3", "sex", "year", "age"):
        row = [0.0] * len(inputs.LEVELS)
        for lv, s in zip(sub["level"].to_list(), sub["share"].to_list(), strict=True):
            row[lv] = s
        grid[(str(iso3), str(sex), int(year), int(age))] = row
    out: dict[str, dict[str, list[list[float]]]] = {}
    base_only = []
    for iso3 in sorted({k[0] for k in grid}):
        out[iso3] = {}
        has_past = (iso3, "female", 1950, 30) in grid
        if not has_past:
            base_only.append(iso3)
        for sex in ("female", "male"):
            rows = []
            for c in years:
                read = c + READ_OFFSET
                if not has_past and read < BASE_YEAR:
                    age = min(95, 5 * ((BASE_YEAR - c) // 5))
                    v = grid.get((iso3, sex, BASE_YEAR, age)) or grid[(iso3, sex, BASE_YEAR, 95)]
                else:
                    y0 = read - read % 5
                    f = (read - y0) / 5
                    a = grid[(iso3, sex, y0, 30)]
                    b = grid.get((iso3, sex, y0 + 5, 30), a)
                    v = [(1 - f) * x + f * y for x, y in zip(a, b, strict=True)]
                t = sum(v)
                rows.append([round(x / t, 5) for x in v])
            out[iso3][sex] = rows
    return out, base_only


def build(start: int = 1950, end: int = 2026) -> list[Path]:
    from ..build import load_indicators
    from ..wealth.inputs import load_lineup

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    years = range(start, end + 1)
    countries = sorted(load_indicators(1950, 1950)["iso3"].unique().to_list())
    regions = dict(load_lineup().select("iso3", "region").unique().iter_rows())
    shares, base_only = cohort_shares(inputs.wcde_shares(), years)
    corr = gdim_correlations(inputs.gdim_tables())
    rho, report = correlations(corr, regions, countries, years)

    by_region: dict[str, list[str]] = {}
    for iso3 in shares:
        if iso3 in base_only:
            continue
        by_region.setdefault(regions.get(iso3, ""), []).append(iso3)
    table: dict[str, Any] = {}
    borrowed = []
    for iso3 in countries:
        if iso3 in shares:
            sh, basis = shares[iso3], "base-year" if iso3 in base_only else "country"
        else:
            members = by_region.get(regions.get(iso3, ""), []) or list(shares)
            sh = {
                sex: [
                    [round(sum(shares[m][sex][i][k] for m in members) / len(members), 5)
                     for k in range(len(inputs.LEVELS))]
                    for i in range(len(years))
                ]
                for sex in ("female", "male")
            }  # fmt: skip
            basis = "region"
            borrowed.append(iso3)
        table[iso3] = {
            "female": sh["female"],
            "male": sh["male"],
            "sharesBasis": basis,
            **rho[iso3],
        }

    TABLE.write_text(json.dumps({"start": start, "end": end, "levels": list(inputs.LEVELS),
                                 "readOffset": READ_OFFSET, "firstProjected": FIRST_PROJECTED,
                                 "countries": table}))  # fmt: skip
    report.update({
        "countries": len(table),
        "shares_from_region": borrowed,
        "shares_before_2020_from_base_year": base_only,
        "examples": {
            iso3: {
                "female_1960": table[iso3]["female"][1960 - start],
                "male_1990": table[iso3]["male"][1990 - start],
                "rho_1960": table[iso3]["rho"][1960 - start],
            }
            for iso3 in ("IND", "NGA", "USA", "BRA", "ETH", "CHN")
            if iso3 in table
        },
    })  # fmt: skip
    rep = OUT_DIR / "report.json"
    rep.write_text(json.dumps(report, indent=1))
    return [TABLE, rep]
