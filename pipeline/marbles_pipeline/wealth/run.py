"""`marbles-pipeline wealth`: build country distributions and the global percentile scale.

Writes ``data/interim/wealth/``:

- ``global_percentiles.parquet``: per country × year, the global percentile at each within-country
  rank in ``KNOTS``, its standard deviation across uncertainty replicates, the level's basis
  and log-SD.
- ``report.json``: world Gini by year and checks against PIP's own global poverty rate.
"""

from __future__ import annotations

import json
import math
from typing import Any

import numpy as np
import polars as pl

from ..paths import INTERIM_DIR
from . import inputs
from .model import (
    BACKCAST_ELASTICITY_SD,
    BACKCAST_SD_PER_YEAR,
    DONOR_SD,
    DONORS,
    EXTRAPOLATION_SD_CAP,
    EXTRAPOLATION_SD_PER_YEAR,
    KNOTS,
    LOG_SD,
    PIP_START,
    URBAN_ONLY_SD,
    Basis,
    gini,
    global_percentiles,
    interpolate_shape,
    lognormal_rel,
    raise_top,
    share_below,
)

OUT_DIR = INTERIM_DIR / "wealth"
POVERTY_LINE = 3.0  # $/day, 2021 PPP: PIP's international poverty line
REPLICATES = 64
SEED = 0x3EA17


def _growth_index(mpd: pl.DataFrame, region_of: dict[str, str], years: range) -> Any:
    """GDP per capita relative to 1981: own Maddison series, chained to its region's before it."""
    own: dict[str, dict[int, float]] = {}
    for (iso3,), g in mpd.partition_by("iso3", as_dict=True).items():
        own[str(iso3)] = dict(zip(g["year"].to_list(), g["gdppc"].to_list(), strict=True))

    # Regional index from countries whose series cover every year back to the start.
    region_idx: dict[str, dict[int, float]] = {}
    for region in set(region_of.values()):
        members = [c for c, r in region_of.items() if r == region and c in own]
        full = [c for c in members if all(y in own[c] for y in years if y <= PIP_START)]
        if not full:
            continue
        idx = {}
        for y in years:
            if y > PIP_START:
                continue
            vals = [math.log(own[c][y] / own[c][PIP_START]) for c in full]
            idx[y] = math.exp(sum(vals) / len(vals))
        region_idx[region] = idx

    def index(iso3: str, year: int) -> float:
        series = own.get(iso3, {})
        r = region_idx.get(region_of.get(iso3, ""), {})
        if PIP_START in series and year in series:
            return series[year] / series[PIP_START]
        covered = [y for y in series if y <= PIP_START]
        if PIP_START in series and covered and r:
            first = min(covered)
            return series[first] / series[PIP_START] * r[year] / r[first]
        if r:
            return r[year]
        return 1.0

    return index


def build(reference_year: int, start: int = 1950) -> pl.DataFrame:
    years = range(start, reference_year + 1)
    pop_df = inputs.load_population(start, reference_year)
    countries = sorted(pop_df["iso3"].unique().to_list())
    iso2_to_iso3 = dict(pop_df.select("iso2", "iso3").unique().drop_nulls().iter_rows())
    pop = {(r["iso3"], r["year"]): r["pop"] for r in pop_df.iter_rows(named=True)}
    lineup = inputs.load_lineup()
    shapes = inputs.load_shapes()
    mpd = inputs.load_maddison()
    wid = inputs.load_wid_top1(iso2_to_iso3)
    print(f"inputs: {lineup['iso3'].n_unique()} PIP countries, {shapes.height} survey shapes, "
          f"{mpd['iso3'].n_unique()} Maddison, {wid['iso3'].n_unique()} WID")  # fmt: skip

    region_of = dict(lineup.select("iso3", "region").unique("iso3").iter_rows())
    growth = _growth_index(mpd, region_of, years)
    top1 = {
        str(k[0]): dict(zip(g["year"].to_list(), g["top1"].to_list(), strict=True))
        for k, g in wid.partition_by("iso3", as_dict=True).items()
    }
    lineup_by = {str(k[0]): g for k, g in lineup.partition_by("iso3", as_dict=True).items()}
    shapes_by = {str(k[0]): g for k, g in shapes.partition_by("iso3", as_dict=True).items()}
    # A fallback spread for modeled countries without a median: the median of fitted sigmas.
    sigma_default = 0.75

    levels: dict[tuple[str, int], np.ndarray] = {}
    basis: dict[tuple[str, int], Basis] = {}

    def wid_share(iso3: str, year: int) -> float | None:
        series = top1.get(iso3)
        if not series:
            return None
        ys = sorted(series)
        y = min(max(year, ys[0]), ys[-1])
        nearest = min(ys, key=lambda v: abs(v - y))
        return float(series[nearest])

    for iso3 in countries:
        if iso3 not in lineup_by:
            continue
        lu = lineup_by[iso3].sort("year")
        by_year = {r["year"]: r for r in lu.iter_rows(named=True)}
        urban_only = lu["level"][0] == "urban"
        sh = shapes_by.get(iso3)
        survey_years = sorted(set(sh["survey_year"].to_list())) if sh is not None else []
        first_lu, last_lu = min(by_year), max(by_year)
        for year in years:
            ly = by_year[min(max(year, first_lu), last_lu)]
            wtype = ly["welfare_type"]
            if sh is not None:
                cand = sh.filter(pl.col("welfare_type") == wtype)
                if cand.is_empty():
                    cand = sh
                surveys = [
                    (int(r["survey_year"]), np.asarray(r["rel"], dtype=float))
                    for r in cand.unique("survey_year", keep="first")
                    .sort("survey_year")
                    .iter_rows(named=True)
                ]
                rel = interpolate_shape(year, surveys)
            else:
                rel = lognormal_rel(ly["mean"], ly["median"], sigma_default)

            if year >= PIP_START:
                mean = ly["mean"]
                est = ly["estimation_type"]
                sd = LOG_SD.get(est, 0.25)
                code = "modeled" if est == "CMD estimation" else est
                if est == "extrapolation" and survey_years:
                    gap = min(abs(year - y) for y in survey_years)
                    sd = min(EXTRAPOLATION_SD_CAP, sd + EXTRAPOLATION_SD_PER_YEAR * gap)
                if year > last_lu:
                    code, sd = "extrapolation", min(EXTRAPOLATION_SD_CAP, sd + 0.02)
            else:
                g = growth(iso3, year)
                mean = by_year[PIP_START]["mean"] * g
                base = LOG_SD.get(by_year[PIP_START]["estimation_type"], 0.25)
                sd = math.sqrt(
                    base**2
                    + (BACKCAST_ELASTICITY_SD * abs(math.log(g))) ** 2
                    + (BACKCAST_SD_PER_YEAR * (PIP_START - year)) ** 2
                )
                code = "backcast"
            if urban_only:
                sd = math.sqrt(sd**2 + URBAN_ONLY_SD**2)
            levels[(iso3, year)] = raise_top(rel * mean, wid_share(iso3, year))
            basis[(iso3, year)] = Basis(code, sd)

    missing = [c for c in countries if (c, start) not in levels]
    for iso3 in missing:
        donor = DONORS.get(iso3)
        if donor is None or (donor, start) not in levels:
            raise ValueError(f"{iso3}: no PIP estimate and no donor country")
        for year in years:
            levels[(iso3, year)] = levels[(donor, year)]
            basis[(iso3, year)] = Basis("donor", DONOR_SD)

    rng = np.random.default_rng(SEED)
    z = rng.standard_normal((REPLICATES, len(countries)))
    rows: list[dict[str, Any]] = []
    report: dict[str, Any] = {"years": {}}
    pip_pov = (
        lineup.join(pop_df.select("iso3", "year", "pop"), on=["iso3", "year"])
        .group_by("year")
        .agg(((pl.col("headcount") * pl.col("pop")).sum() / pl.col("pop").sum()).alias("pov"))
    )
    pip_pov_by = dict(pip_pov.iter_rows())
    for year in years:
        lv = {c: levels[(c, year)] for c in countries}
        pp = {c: pop[(c, year)] for c in countries}
        central = global_percentiles(lv, pp, KNOTS)
        reps = np.stack(
            [
                np.stack(
                    [
                        g
                        for _, g in sorted(
                            global_percentiles(
                                {
                                    c: lv[c] * math.exp(basis[(c, year)].log_sd * z[r, i])
                                    for i, c in enumerate(countries)
                                },
                                pp,
                                KNOTS,
                            ).items()
                        )
                    ]
                )
                for r in range(REPLICATES)
            ]
        )
        spread = reps.std(axis=0)
        for i, c in enumerate(countries):
            b = basis[(c, year)]
            rows.append(
                {
                    "iso3": c,
                    "year": year,
                    "basis": b.code,
                    "log_sd": b.log_sd,
                    "mean": float(lv[c].mean()),
                    "gp": central[c].tolist(),
                    "gp_sd": spread[i].tolist(),
                }
            )
        report["years"][year] = {
            "gini": round(gini(lv, pp), 4),
            "share_below_3": round(share_below(lv, pp, POVERTY_LINE), 4),
            "pip_share_below_3": round(pip_pov_by[year], 4) if year in pip_pov_by else None,
        }
    out = pl.DataFrame(rows)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out.write_parquet(OUT_DIR / "global_percentiles.parquet")
    report["basis_counts"] = dict(out.group_by("basis").len().sort("basis").iter_rows())
    (OUT_DIR / "report.json").write_text(json.dumps(report, indent=1) + "\n")
    return out
