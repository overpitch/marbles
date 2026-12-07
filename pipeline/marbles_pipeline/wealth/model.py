"""Country welfare distributions by year, and the global percentile scale built from them.

For every country and year (1950 → reference year) the model holds 100 percentile levels of
welfare per person per day (2021 PPP dollars):

- **Shape** (how unequal): PIP survey percentiles, interpolated between a country's surveys and
  held flat beyond them. Countries without any survey get a log-normal fitted to PIP's modeled
  mean and median.
- **Level** (how rich): PIP's line-up mean for 1981 onward (survey, interpolated, extrapolated
  or modeled, as PIP labels each year). Before 1981 the 1981 mean is carried back with Maddison
  GDP per capita growth, with elasticity 1.
- **Top 1%**: surveys miss the richest, so the top percentile's level is raised, where WID's top
  1% share of pre-tax national income is higher, until its share matches WID's.
- **Territories PIP does not cover** borrow a donor country's distribution.

The global percentile of a person at within-country rank r is the share of the world's
population, weighted by WPP, living on less. Ranks within a country are per person.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np

PIP_START = 1981
BINS = 100
MIDPOINTS = (np.arange(BINS) + 0.5) / BINS
# Within-country ranks stored in the shard: every 5%, and every 1% in the bottom and top 5%,
# where a country's first and last percentiles can sit far from the rest.
KNOTS = np.round(
    np.unique(np.concatenate([np.linspace(0.0, 1.0, 21), [0.01, 0.02, 0.03, 0.04],
                              [0.96, 0.97, 0.98, 0.99]])),
    2,
)  # fmt: skip

# Territories with no PIP estimate: the country whose distribution stands in for them.
DONORS = {
    "REU": "FRA", "MYT": "FRA", "GUF": "FRA", "GLP": "FRA", "MTQ": "FRA", "BLM": "FRA",
    "WLF": "FRA", "SPM": "FRA", "ESH": "MAR", "BES": "CUW", "AIA": "KNA", "MSR": "ATG",
    "COK": "NZL", "NIU": "NZL", "TKL": "NZL", "SHN": "GBR", "FLK": "GBR", "VAT": "ITA",
}  # fmt: skip

# Uncertainty of a country-year's level, as a standard deviation of its log mean.
LOG_SD = {"survey": 0.05, "interpolation": 0.08, "extrapolation": 0.08, "CMD estimation": 0.25}
EXTRAPOLATION_SD_PER_YEAR = 0.01
EXTRAPOLATION_SD_CAP = 0.30
BACKCAST_ELASTICITY_SD = 0.3  # uncertainty in how survey means follow GDP growth
BACKCAST_SD_PER_YEAR = 0.003  # Maddison's own uncertainty, growing with distance
DONOR_SD = 0.40
URBAN_ONLY_SD = 0.15  # an urban-only series stands in for the nation (Argentina)


@dataclass(frozen=True)
class Basis:
    code: str  # survey | interpolation | extrapolation | modeled | backcast | donor
    log_sd: float


def lognormal_rel(mean: float, median: float | None, sigma_default: float) -> np.ndarray:
    """Percentile means (relative to the mean) of a log-normal with the given mean and median."""
    if median and median > 0 and mean > median:
        sigma = math.sqrt(2 * math.log(mean / median))
    else:
        sigma = sigma_default
    nd = NormalDist()
    edges = np.linspace(0, 1, BINS + 1)
    z = np.array([nd.inv_cdf(min(max(p, 1e-12), 1 - 1e-12)) for p in edges])
    cdf = np.array([nd.cdf(v - sigma) for v in z])
    return np.asarray((cdf[1:] - cdf[:-1]) * BINS)


def interpolate_shape(year: int, surveys: list[tuple[int, np.ndarray]]) -> np.ndarray:
    """Relative percentile levels in ``year`` from the surveys around it (held flat outside)."""
    years = [y for y, _ in surveys]
    if year <= years[0]:
        return surveys[0][1]
    if year >= years[-1]:
        return surveys[-1][1]
    for (y0, a), (y1, b) in zip(surveys, surveys[1:], strict=False):
        if y0 <= year <= y1:
            w = (year - y0) / (y1 - y0) if y1 > y0 else 0.0
            rel = (1 - w) * a + w * b
            return np.asarray(rel / rel.mean())
    raise AssertionError("unreachable")


def raise_top(levels: np.ndarray, top1_share: float | None) -> np.ndarray:
    """Raise the top percentile so it holds ``top1_share`` of the total, if that is higher."""
    if top1_share is None or not 0 < top1_share < 1:
        return levels
    rest = float(levels[:-1].sum())
    target = top1_share / (1 - top1_share) * rest
    if target <= levels[-1]:
        return levels
    out = levels.copy()
    out[-1] = target
    return out


def global_percentiles(
    levels: dict[str, np.ndarray], pop: dict[str, float], ranks: np.ndarray
) -> dict[str, np.ndarray]:
    """For each country, the global percentile (0–100) of people at within-country ``ranks``."""
    codes = sorted(levels)
    all_levels = np.concatenate([levels[c] for c in codes])
    weights = np.concatenate([np.full(BINS, pop[c] / BINS) for c in codes])
    order = np.argsort(all_levels, kind="stable")
    sorted_levels = all_levels[order]
    cum = np.concatenate([[0.0], np.cumsum(weights[order])])
    total = cum[-1]
    out: dict[str, np.ndarray] = {}
    for c in codes:
        x = np.interp(ranks, MIDPOINTS, levels[c])
        lo = np.searchsorted(sorted_levels, x, side="left")
        hi = np.searchsorted(sorted_levels, x, side="right")
        out[c] = 100 * (cum[lo] + (cum[hi] - cum[lo]) / 2) / total
    return out


def gini(levels: dict[str, np.ndarray], pop: dict[str, float]) -> float:
    """Gini of the world distribution (each percentile bin treated as equal incomes)."""
    codes = sorted(levels)
    x = np.concatenate([levels[c] for c in codes])
    w = np.concatenate([np.full(BINS, pop[c] / BINS) for c in codes])
    o = np.argsort(x)
    x, w = x[o], w[o]
    cw = np.cumsum(w) / w.sum()
    cx = np.cumsum(x * w) / (x * w).sum()
    area = np.sum((cw - np.concatenate([[0], cw[:-1]])) * (cx + np.concatenate([[0], cx[:-1]])))
    return float(1 - area)


def share_below(levels: dict[str, np.ndarray], pop: dict[str, float], line: float) -> float:
    total = sum(pop.values())
    below = sum(pop[c] / BINS * float((levels[c] < line).sum()) for c in levels)
    return below / total
