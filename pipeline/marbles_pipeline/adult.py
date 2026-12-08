"""Income as an adult: how strongly a household's place follows the parents' (World Bank GDIM
income database).

GDIM's income database gives, for 87 economies, the intergenerational income elasticity (IGE):
the slope of sons' log income on fathers' log income, for people born in the 1980s and 1990s.
Where the spread of log income is the same in both generations, the elasticity equals the
correlation between parents' and children's log incomes, which is the correlation Marbles uses
between the two generations' positions (assumed). It is capped at ``MAX_R``. Economies without an
estimate take their region's mean (the pooled mean where the region has fewer than
``MIN_REGION``).

How closely the household follows the person's own schooling is not set here: the engine takes
the family stage's correlations of women's and men's schooling with household wealth, fitted to
DHS schooling by wealth quintile (``FamilyTables.motherRho``, ``fatherRho``).
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from .fetch import source_dir
from .uncertainty import (
    ADULT_R_BORROWED_SD,
    ADULT_R_SD,
    BASIS_ADULT_WEALTH_V1,
    basis,
)

SOURCE_ID = "gdim-income-2025"
FILE = "IGE_Munoz_VanderWeide_June2025.dta"
MAX_R = 0.85
MIN_REGION = 3


def elasticities() -> dict[str, float]:
    df = pd.read_stata(source_dir(SOURCE_ID) / FILE)
    return {str(c): float(v) for c, v in zip(df["code"], df["IGE"], strict=True) if v == v}


def persistence(countries: list[str], regions: dict[str, str]) -> dict[str, dict[str, Any]]:
    """Per country: r (parent-child correlation of positions), its SD and basis."""
    ige = {k: min(v, MAX_R) for k, v in elasticities().items()}
    by_region: dict[str, list[float]] = {}
    for iso3, v in ige.items():
        by_region.setdefault(regions.get(iso3, ""), []).append(v)
    pooled = sum(ige.values()) / len(ige)
    out: dict[str, dict[str, Any]] = {}
    for iso3 in countries:
        if iso3 in ige:
            r, sd, b = ige[iso3], ADULT_R_SD, "country"
        else:
            vals = by_region.get(regions.get(iso3, ""), [])
            if len(vals) >= MIN_REGION:
                r, b = sum(vals) / len(vals), "region"
            else:
                r, b = pooled, "pooled"
            sd = ADULT_R_BORROWED_SD
        out[iso3] = {
            "r": round(r, 4),
            "rSd": sd,
            "basis": b,
            "uncertainty": basis("assumed", BASIS_ADULT_WEALTH_V1),
            "src": [SOURCE_ID],
        }
    return out
