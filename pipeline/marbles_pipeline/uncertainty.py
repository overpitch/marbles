"""Uncertainty schedules for figures whose source publishes no interval.

WPP 2024 publishes no uncertainty intervals for its 1950-2023 estimates, and its probabilistic
projection intervals are not used yet. Until source-based intervals (e.g. UN IGME for child
mortality) and fidelity tiers (M4) replace them, the pipeline assigns these documented,
*assumed* margins. They widen for earlier years, when vital registration and surveys were
sparser, and again for projected years.

Each schedule gives a standard deviation per calendar year. In the engine, a table's shock for a
year is sd[year] * z, where z is one standard-normal draw per parameter group and replicate, so
errors stay correlated across years within a country.

The methodology page (docs/methodology/en/uncertainty.md) documents these values; keep the two
in step.
"""

from __future__ import annotations

from dataclasses import dataclass

BASIS_ASSUMED_WPP_V1 = "assumed-wpp-v1"


@dataclass(frozen=True)
class Schedule:
    """Piecewise-linear SD by year: `start` until `anchor_year`, then linear to `settled` by
    `settled_year`, constant through the estimate years, `projected` from `projected_from`."""

    start: float
    settled: float
    projected: float
    anchor_year: int = 1950
    settled_year: int = 1990
    projected_from: int = 2024

    def sd(self, year: int) -> float:
        if year >= self.projected_from:
            return self.projected
        if year <= self.anchor_year:
            return self.start
        if year >= self.settled_year:
            return self.settled
        f = (year - self.anchor_year) / (self.settled_year - self.anchor_year)
        return self.start + f * (self.settled - self.start)

    def series(self, start: int, end: int) -> list[float]:
        return [round(self.sd(y), 4) for y in range(start, end + 1)]


# Births by country: multiplicative (log-scale) SD.
BIRTHS_LOG_SD = Schedule(start=0.10, settled=0.03, projected=0.04)

# Probability of dying by country x sex: logit-scale SD.
Q_LOGIT_SD = Schedule(start=0.20, settled=0.06, projected=0.08)

# Share of a birth cohort living abroad, by birth country: logit-scale SD. Before 1990 the
# shares are held at their 1990 values, so the margin there is wide.
MIGRATION_LOGIT_SD = Schedule(start=0.5, settled=0.15, projected=0.2, projected_from=2025)
BASIS_ASSUMED_MIGRATION_V1 = "assumed-migration-v1"


def basis(kind: str = "assumed", basis_id: str = BASIS_ASSUMED_WPP_V1) -> dict[str, str]:
    return {"kind": kind, "basis": basis_id}
