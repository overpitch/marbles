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

# Share of a birth cohort living abroad, by birth country: logit-scale SD. 1960-1980 come from
# the World Bank's census-round stocks, with interpolation between decades and before 1960 the
# 1960 shares, so the margin widens going back.
MIGRATION_LOGIT_SD = Schedule(start=0.4, settled=0.15, projected=0.2, projected_from=2025)
BASIS_ASSUMED_MIGRATION_V2 = "assumed-migration-v2"

# Share of a birth cohort at each level of schooling (WCDE), by birth country: logit-scale SD on
# the cumulative shares, by birth year. WCDE publishes no intervals for its reconstruction;
# births from 1989 read projected years (age 30-34 after 2020). Places without their own WCDE
# table add SCHOOLING_BORROWED_SD (region mean) or SCHOOLING_BASE_YEAR_SD (2020 table read at
# older ages) in quadrature.
SCHOOLING_LOGIT_SD = Schedule(start=0.3, settled=0.12, projected=0.25, settled_year=1975,
                              projected_from=1989)  # fmt: skip
SCHOOLING_BORROWED_SD = 0.4
SCHOOLING_BASE_YEAR_SD = 0.15
BASIS_SCHOOLING_V1 = "schooling-v1"

# Completed fertility of a birth cohort (WPP), by birth country: log-scale SD for the years WPP
# estimates, by the year the cohort is aged 30 (WPP's projected years carry its own 80%
# interval). The relative fertility by schooling (WIC2023, 2020-2025) is held for every cohort:
# its log ratios are scaled by 1 + FERTILITY_GRADIENT_SD * z in each world (assumed).
FERTILITY_LOG_SD = Schedule(start=0.10, settled=0.04, projected=0.04)
FERTILITY_GRADIENT_SD = 0.25
BASIS_FERTILITY_V1 = "fertility-v1"

# Income as an adult: correlation of the drawn person's household position with the parents'
# (GDIM income elasticity, no published SE: assumed SD, wider where borrowed from the region).
# The correlation with their own schooling is the family stage's (family/run.py: fitted to DHS
# tables, or ASSUMED_HIGH_INCOME).
ADULT_R_SD = 0.08
ADULT_R_BORROWED_SD = 0.15
BASIS_ADULT_WEALTH_V1 = "adult-wealth-v1"


# The family a drawn person is born into, from published tables (family stage). The urban share
# (WUP, no published intervals): logit-scale SD by birth year (assumed). The parents' shares by
# level: the schooling schedule at the mothers' typical birth year (birth year - 28), plus
# SCHOOLING_BORROWED_SD where the country takes its region's mean. The correlation between the
# mother's and father's positions is assumed.
URBAN_LOGIT_SD = Schedule(start=0.3, settled=0.1, projected=0.15, projected_from=2025)
PARENTS_MOTHER_AGE = 28
PARENTS_RHO = 0.6
PARENTS_RHO_SD = 0.1
BASIS_FAMILY_V1 = "family-v1"


def basis(kind: str = "assumed", basis_id: str = BASIS_ASSUMED_WPP_V1) -> dict[str, str]:
    return {"kind": kind, "basis": basis_id}
