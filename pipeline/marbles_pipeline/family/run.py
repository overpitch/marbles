"""`marbles-pipeline family`: whether a drawn person is born in a town or a rural area, and their
parents' schooling, from published tables, for every country and birth year.

Survey tables (birth hands) give these jointly where a survey reaches; this stage gives them
everywhere else. Each is a position on a standard normal scale tied to the household's wealth
position (the probit of its within-country rank) by a correlation:

**Urban or rural.** A birth is urban when its position is above the cut that leaves the
country's urban share of the population (WUP 2025, national definitions, mid-year of the birth
year) above it. The share of births in towns is taken to be the share of people (assumed). The
correlation with household wealth is fitted to each DHS survey's published shares of the urban
and the rural population in each wealth quintile: the urban share the survey implies is the one
that makes each quintile a fifth of all people, and the correlation is the one whose model best
reproduces the urban share in each quintile.

**Mother's and father's schooling.** The mother's position is among the mothers of the year's
births. Their shares by level combine the WCDE shares of the women of each birth cohort (read at
ages 30-34, or for cohorts born before 1918 at their age in 1950) with WPP's shares of the year's
births by the mother's 5-year age group; within a cohort, births lean to the levels with more
children, by the WIC2023 fertility ratios the children's model uses. Fathers are taken to be 4
years older than mothers (assumed), with the men's shares weighted the same way (assumed). The
correlations of the mother's and the father's positions with household wealth are fitted to each
DHS survey's published shares of women and of men by schooling in each wealth quintile (ages
15-49, an assumed stand-in for parents); the correlation between the mother's and the father's
position is assumed (0.6, uncertainty.py).

A country's correlation is the mean of its surveys' fits; countries without a fit take their
region's mean (at least ``MIN_REGION`` countries), else the mean of all fitted countries. DHS
surveys reach only countries with household incomes up to about Brazil's, and their wealth index
counts the goods and services that separate towns from the countryside, which ties it to urban
living more closely than income is. Countries without a fit whose mean household income (PIP
line-up, 2019) is above that of every fitted country take assumed, weaker correlations
(``ASSUMED_HIGH_INCOME``): an urban correlation of 0.25 puts the average rural household about a
third of a standard deviation below the average urban one, and 0.4 for schooling is in the range
reported for parents' schooling and household income in high-income countries.

Writes ``data/interim/family/family.json`` and ``report.json``.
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
from ..schooling import inputs as school_inputs
from . import inputs

OUT_DIR = INTERIM_DIR / "family"
TABLE = OUT_DIR / "family.json"
READ_OFFSET = 32  # as in the schooling stage: cohort c read at ages 30-34 in c + 32
WCDE_FIRST, BASE_YEAR = 1950, 2020
FATHER_OLDER = 4  # years (assumed; as in the children model)
MIN_REGION = 3
RHO_GRID = np.round(np.arange(0.0, 0.971, 0.001), 3)
MIN_SD = 0.05  # floor on a country's correlation SD (one survey, or surveys that agree)
DEGENERATE = 0.97  # skip a schooling table whose most common level holds more than this
INCOME_YEAR = 2019
ASSUMED_HIGH_INCOME = {"urban": (0.25, 0.15), "mother": (0.4, 0.15), "father": (0.4, 0.15)}

_N = NormalDist()
_erf = np.vectorize(math.erf)
_J = 20
FIFTH_Z = np.array([[_N.inv_cdf((q + (j + 0.5) / _J) / 5) for j in range(_J)] for q in range(5)])


def _phi(x: np.ndarray) -> np.ndarray:
    out: np.ndarray = 0.5 * (1.0 + _erf(x / math.sqrt(2.0)))
    return out


def _probit(p: float) -> float:
    return _N.inv_cdf(min(1 - 1e-9, max(1e-9, p)))


def fit_urban(urban: list[float], rural: list[float]) -> tuple[float, float] | None:
    """(urban share, correlation) from the shares of the urban and rural population in each
    wealth quintile (poorest first). None where the table cannot identify them."""
    u, r = np.array(urban), np.array(rural)
    d = u - r
    if float(np.sum(d * d)) < 1e-8:
        return None
    s = float(np.sum((0.2 - r) * d) / np.sum(d * d))
    if not 0.02 < s < 0.98:
        return None
    obs = np.clip(s * u / 0.2, 0.0, 1.0)  # share urban in each quintile
    c = _probit(1 - s)
    best, err = 0.0, math.inf
    for rho in RHO_GRID:
        sd = math.sqrt(1 - rho * rho)
        model = _phi((rho * FIFTH_Z - c) / sd).mean(axis=1)
        e = float(np.sum((model - obs) ** 2))
        if e < err:
            best, err = float(rho), e
    return s, best


def fit_schooling(shares: list[list[float]]) -> float | None:
    """Correlation of schooling with household wealth from the shares by level in each wealth
    quintile (poorest first), on thresholds from the quintiles' mean shares."""
    p = np.array(shares)
    marg = p.mean(axis=0)
    if marg.max() > DEGENERATE:
        return None
    cum_m = np.cumsum(marg)[:-1]
    keep = (cum_m > 1e-4) & (cum_m < 1 - 1e-4)
    t = np.array([_probit(float(x)) for x in cum_m])[keep]
    obs = np.cumsum(p, axis=1)[:, :-1][:, keep]
    best, err = 0.0, math.inf
    for rho in RHO_GRID:
        sd = math.sqrt(1 - rho * rho)
        model = _phi((t[None, None, :] - rho * FIFTH_Z[:, :, None]) / sd).mean(axis=1)
        e = float(np.sum((model - obs) ** 2))
        if e < err:
            best, err = float(rho), e
    return best


def _mean_sd(vals: list[float]) -> tuple[float, float]:
    m = sum(vals) / len(vals)
    sd = math.sqrt(sum((v - m) ** 2 for v in vals) / (len(vals) - 1)) if len(vals) > 1 else 0.0
    return m, sd


def by_country(
    fits: dict[str, list[float]],
    regions: dict[str, str],
    countries: list[str],
    beyond: set[str],
    assumed: tuple[float, float],
) -> tuple[dict[str, dict[str, Any]], dict[str, int]]:
    """Per country: rho, sd, basis (country / region / pooled / assumed). Countries in
    `beyond` without a fit take `assumed` (rho, sd)."""
    own = {c: _mean_sd(v) for c, v in fits.items() if v}
    region_vals: dict[str, list[float]] = {}
    for c, (m, _) in own.items():
        region_vals.setdefault(regions.get(c, ""), []).append(m)
    pooled = _mean_sd([m for m, _ in own.values()])
    out: dict[str, dict[str, Any]] = {}
    counts = {"country": 0, "region": 0, "pooled": 0, "assumed": 0}
    for c in countries:
        if c in own:
            m, sd, kind = *own[c], "country"
        elif c in beyond:
            m, sd, kind = assumed[0], assumed[1], "assumed"
        elif len(region_vals.get(regions.get(c, ""), [])) >= MIN_REGION:
            m, sd, kind = *_mean_sd(region_vals[regions[c]]), "region"
        else:
            m, sd, kind = *pooled, "pooled"
        if kind != "assumed":
            sd = max(MIN_SD, sd)
        out[c] = {"rho": round(m, 3), "sd": round(sd, 3), "basis": kind}
        counts[kind] += 1
    return out, counts


class CohortShares:
    """WCDE shares by level of the people of a birth cohort (any cohort from the 1890s)."""

    def __init__(self, wcde: pl.DataFrame, wcde_1950: pl.DataFrame) -> None:
        self.grid: dict[tuple[str, str, int, int], list[float]] = {}
        for df in (wcde, wcde_1950):
            for (iso3, sex, year, age), sub in df.group_by("iso3", "sex", "year", "age"):
                row = [0.0] * len(school_inputs.LEVELS)
                for lv, s in zip(sub["level"].to_list(), sub["share"].to_list(), strict=True):
                    row[lv] = s
                self.grid[(str(iso3), str(sex), int(year), int(age))] = row
        self.countries = sorted({k[0] for k in self.grid})

    def has_past(self, iso3: str) -> bool:
        return (iso3, "female", WCDE_FIRST, 30) in self.grid

    def row(self, iso3: str, sex: str, cohort: int) -> list[float]:
        read = cohort + READ_OFFSET
        g = self.grid
        if not self.has_past(iso3) and read < BASE_YEAR:
            age = min(95, max(30, 5 * ((BASE_YEAR - cohort) // 5)))
            v = g.get((iso3, sex, BASE_YEAR, age)) or g[(iso3, sex, BASE_YEAR, 95)]
        elif read < WCDE_FIRST:
            age = min(95, max(30, 5 * ((WCDE_FIRST - cohort) // 5)))
            v = g.get((iso3, sex, WCDE_FIRST, age)) or g[(iso3, sex, WCDE_FIRST, 95)]
        else:
            y0 = read - read % 5
            f = (read - y0) / 5
            a = g[(iso3, sex, y0, 30)]
            b = g.get((iso3, sex, y0 + 5, 30), a)
            v = [(1 - f) * x + f * y for x, y in zip(a, b, strict=True)]
        t = sum(v)
        return [x / t for x in v]


def parents_shares(
    shares: CohortShares,
    iso3: str,
    by_age: dict[int, list[tuple[int, float]]],
    log_rel: list[float],
    years: range,
) -> dict[str, list[list[float]]]:
    """Shares by level of the mothers and of the fathers of each year's births."""
    w = [math.exp(x) for x in log_rel]
    out: dict[str, list[list[float]]] = {"mothers": [], "fathers": []}
    for y in years:
        for key, sex, older in (("mothers", "female", 0), ("fathers", "male", FATHER_OLDER)):
            acc = [0.0] * len(w)
            for age, share in by_age[y]:
                row = shares.row(iso3, sex, y - age - 2 - older)
                weighted = [r * f for r, f in zip(row, w, strict=True)]
                t = sum(weighted)
                for k in range(len(w)):
                    acc[k] += share * weighted[k] / t
            t = sum(acc)
            out[key].append([round(x / t, 5) for x in acc])
    return out


def build(start: int = 1950, end: int = 2026) -> list[Path]:
    from ..build import load_fertility, load_indicators
    from ..wealth.inputs import load_lineup

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    years = range(start, end + 1)
    countries = sorted(load_indicators(1950, 1950)["iso3"].unique().to_list())
    regions = dict(load_lineup().select("iso3", "region").unique().iter_rows())

    # Correlations from the DHS published tables.
    urban_fits: dict[str, list[float]] = {}
    urban_check = []
    for r in inputs.wealth_by_residence(verbose=False).iter_rows(named=True):
        fit = fit_urban(r["urban"], r["rural"])
        if fit:
            urban_fits.setdefault(r["iso3"], []).append(fit[1])
            urban_check.append((r["survey_id"], round(fit[0], 3), fit[1]))
    edu_fits: dict[str, dict[str, list[float]]] = {"women": {}, "men": {}}
    for sex in ("women", "men"):
        for r in inputs.schooling_by_wealth(sex, verbose=False).iter_rows(named=True):
            rho = fit_schooling(r["shares"])
            if rho is not None:
                edu_fits[sex].setdefault(r["iso3"], []).append(rho)
    income = dict(
        load_lineup()
        .filter((pl.col("year") == INCOME_YEAR) & (pl.col("level") == "national"))
        .select("iso3", "mean").iter_rows()
    )  # fmt: skip
    fitted = set(urban_fits) | set(edu_fits["women"])
    top = max(income[c] for c in fitted if c in income)
    beyond = {c for c in countries if c not in fitted and income.get(c, 0.0) > top}
    a = ASSUMED_HIGH_INCOME
    urban_rho, urban_counts = by_country(urban_fits, regions, countries, beyond, a["urban"])
    mother_rho, mother_counts = by_country(edu_fits["women"], regions, countries, beyond,
                                           a["mother"])  # fmt: skip
    father_rho, father_counts = by_country(edu_fits["men"], regions, countries, beyond,
                                           a["father"])  # fmt: skip

    # Urban shares.
    wup = inputs.wup_urban().filter(pl.col("year").is_between(start, end))
    urban: dict[str, list[float]] = {}
    for (iso3,), g in wup.group_by(["iso3"]):
        g = g.sort("year")
        if g["year"].to_list() == list(years):
            urban[str(iso3)] = [round(x, 4) for x in g["urban"].to_list()]

    # Parents' schooling.
    shares = CohortShares(school_inputs.wcde_shares(), inputs.wcde_1950_by_age())
    fert = load_fertility()["countries"]
    pasfr = inputs.wpp_births_by_mother_age().filter(pl.col("year").is_between(start, end))
    by_age_all: dict[str, dict[int, list[tuple[int, float]]]] = {}
    for iso3, year, age, share in pasfr.iter_rows():
        by_age_all.setdefault(iso3, {}).setdefault(year, []).append((age, share))
    parents: dict[str, dict[str, list[list[float]]]] = {}
    for iso3 in countries:
        if iso3 in shares.countries and iso3 in by_age_all:
            parents[iso3] = parents_shares(
                shares, iso3, by_age_all[iso3], fert[iso3]["logRelative"], years
            )

    def region_mean(table: dict[str, Any], iso3: str, key: str | None) -> Any:
        members = [c for c in table if regions.get(c) == regions.get(iso3)]
        if len(members) < MIN_REGION:
            members = list(table)

        def pick(c: str) -> Any:
            return table[c][key] if key else table[c]

        first = pick(members[0])
        if isinstance(first[0], list):
            return [[round(sum(pick(m)[i][k] for m in members) / len(members), 5)
                     for k in range(len(first[i]))] for i in range(len(first))]  # fmt: skip
        return [round(sum(pick(m)[i] for m in members) / len(members), 4)
                for i in range(len(first))]  # fmt: skip

    table: dict[str, Any] = {}
    urban_borrowed, parents_borrowed = [], []
    for iso3 in countries:
        if iso3 in urban:
            u, u_basis = urban[iso3], "country"
        else:
            u, u_basis = region_mean(urban, iso3, None), "region"
            urban_borrowed.append(iso3)
        if iso3 in parents:
            par, p_basis = parents[iso3], "country"
        else:
            par = {k: region_mean(parents, iso3, k) for k in ("mothers", "fathers")}
            p_basis = "region"
            parents_borrowed.append(iso3)
        table[iso3] = {
            "urban": u,
            "urbanBasis": u_basis,
            "urbanRho": urban_rho[iso3],
            "mothers": par["mothers"],
            "fathers": par["fathers"],
            "parentsBasis": p_basis,
            "motherRho": mother_rho[iso3],
            "fatherRho": father_rho[iso3],
        }

    TABLE.write_text(json.dumps({"start": start, "end": end, "levels": list(school_inputs.LEVELS),
                                 "countries": table}))  # fmt: skip
    pooled = {k: _mean_sd([v for vs in f.values() for v in vs])
              for k, f in (("urban", urban_fits), ("women", edu_fits["women"]),
                           ("men", edu_fits["men"]))}  # fmt: skip
    report = {
        "countries": len(table),
        "urban_from_region": urban_borrowed,
        "parents_from_region": parents_borrowed,
        "surveys_fitted": {
            "urban": len(urban_check),
            "women": sum(len(v) for v in edu_fits["women"].values()),
            "men": sum(len(v) for v in edu_fits["men"].values()),
        },  # fmt: skip
        "income_threshold": round(top, 2),
        "basis_counts": {"urban": urban_counts, "mother": mother_counts, "father": father_counts},
        "survey_mean_sd": {k: [round(m, 3), round(s, 3)] for k, (m, s) in pooled.items()},
        "examples": {
            iso3: {
                "urban_1960": table[iso3]["urban"][1960 - start],
                "urban_2020": table[iso3]["urban"][2020 - start],
                "urbanRho": table[iso3]["urbanRho"],
                "mothers_1960": table[iso3]["mothers"][1960 - start],
                "mothers_2000": table[iso3]["mothers"][2000 - start],
                "fathers_2000": table[iso3]["fathers"][2000 - start],
                "motherRho": table[iso3]["motherRho"],
                "fatherRho": table[iso3]["fatherRho"],
            }
            for iso3 in ("IND", "NGA", "USA", "BRA", "CHN", "ETH", "PAK")
            if iso3 in table
        },
    }
    rep = OUT_DIR / "report.json"
    rep.write_text(json.dumps(report, indent=1))
    return [TABLE, rep]
