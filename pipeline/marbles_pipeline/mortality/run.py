"""`marbles-pipeline mortality`: the wealth gradient in death risk at every age, per country, and
the joint under-5 model for countries with survey-based birth hands.

Age bands and where each gradient comes from (log RII, see ``gradients.py``):

- **Under 1, 1 to 4:** the country's published DHS rates by wealth fifth, shrunk toward its
  region; region or pooled means elsewhere.
- **5 to 14:** no comparable source; assumed halfway between the country's 1-to-4 gradient
  and the adult one, with the uncertainty of both.
- **15 to 69:** Broadbent et al. (2026), a meta-analysis of cohort studies of childhood
  economic circumstances and adult mortality: RII 2.33 (95% CI 1.51-3.60). The same for all
  countries, with one shared uncertainty shock.
- **70 and over:** half the adult log RII, since relative differences in death risk narrow in
  old age (assumed).

Under 5, the countryside: the DHS rates by wealth and by residence, with each survey's wealth
mix in towns and in the countryside, give the wealth gradient net of residence and the rural
rate ratio at the same wealth (``rural.py``), pooled and shrunk like the wealth gradient. The
engine uses them for births whose town or countryside comes from the published tables.

Writes ``data/interim/mortality/gradients.parquet`` (public sources only) and, from the MICS
birth histories, ``mics_joint.json`` (pooled coefficients; stays out of releases until the
MICS objectives update is sent, see docs/data-terms.md).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from ..build import load_indicators
from ..family.inputs import wealth_by_residence
from ..paths import INTERIM_DIR, RESTRICTED_DIR
from ..wealth.inputs import load_lineup
from . import gradients, mics_model, rural
from .statcompiler import rates_by_residence, rates_by_wealth

OUT_DIR = INTERIM_DIR / "mortality"
GRADIENTS = OUT_DIR / "gradients.parquet"
MICS_JOINT = OUT_DIR / "mics_joint.json"

BANDS = [0, 1, 5, 15, 70]  # lower bounds (ages) of the bands
ADULT_RII, ADULT_LO, ADULT_HI = 2.33, 1.51, 3.60  # Broadbent et al. 2026
ADULT_G = math.log(ADULT_RII)
ADULT_SD = (math.log(ADULT_HI) - math.log(ADULT_LO)) / (2 * gradients.Z95)
OLD_FACTOR = 0.5  # share of the adult log RII kept from age 70
ADULT_SHOCK = "rr:adult"


def country_table(countries: list[str]) -> tuple[pl.DataFrame, dict[str, Any]]:
    """One row per country: g and sd per band, the basis per band and the shock groups."""
    by_wealth = rates_by_wealth()
    slopes = gradients.survey_slopes(by_wealth)
    regions = dict(load_lineup().select("iso3", "region").unique().iter_rows())
    table, report = gradients.country_gradients(slopes, regions, countries)
    by = {(r["iso3"], r["band"]): r for r in table.iter_rows(named=True)}
    fits = rural.survey_fits(by_wealth, rates_by_residence(), wealth_by_residence())
    net: dict[str, dict[tuple[str, str], dict[str, Any]]] = {}
    for which in ("beta", "rho"):
        t, rep = gradients.country_gradients(rural.as_slopes(fits, which), regions, countries)
        net[which] = {(r["iso3"], r["band"]): r for r in t.iter_rows(named=True)}
        report[f"rural_{which}"] = rep
    report["rural_fits"] = fits.height
    rows = []
    for iso3 in countries:
        inf, ch = by[(iso3, "infant")], by[(iso3, "child")]
        beta = [net["beta"][(iso3, b)] for b in gradients.BANDS]
        rho = [net["rho"][(iso3, b)] for b in gradients.BANDS]
        g514 = 0.5 * (ch["g"] + ADULT_G)
        sd514 = 0.5 * math.sqrt(ch["sd"] ** 2 + ADULT_SD**2)
        rows.append({
            "iso3": iso3,
            "g": [inf["g"], ch["g"], g514, ADULT_G, OLD_FACTOR * ADULT_G],
            "sd": [inf["sd"], ch["sd"], sd514, ADULT_SD, OLD_FACTOR * ADULT_SD],
            "basis": [inf["basis"], ch["basis"], "assumed", "literature", "assumed"],
            "shock": [f"rr:w:{iso3}:infant", f"rr:w:{iso3}:child", f"rr:w:{iso3}:5-14",
                      ADULT_SHOCK, ADULT_SHOCK],
            "dhs_surveys": inf["n_surveys"],
            "rural_beta": [r["g"] for r in beta],
            "rural_beta_sd": [r["sd"] for r in beta],
            "rural_rho": [r["g"] for r in rho],
            "rural_rho_sd": [r["sd"] for r in rho],
            "rural_basis": [r["basis"] for r in rho],
        })  # fmt: skip
    report["slopes"] = slopes.height
    return pl.DataFrame(rows), report


def mics_joint() -> dict[str, Any] | None:
    files = sorted((RESTRICTED_DIR / "harmonized" / "births").glob("*MICS*.parquet"))
    if not files:
        return None
    births = pl.concat([pl.read_parquet(p) for p in files], how="diagonal_relaxed")
    fit = mics_model.fit(births)
    for band in fit["bands"].values():
        # Lower-triangular factor of the covariance, so the engine can draw correlated shocks.
        band["chol"] = np.linalg.cholesky(np.array(band["cov"])).tolist()
        band.pop("baseline_per_1000_months")
    return fit


def build() -> list[Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    countries = sorted(load_indicators(1950, 1950)["iso3"].unique().to_list())
    table, report = country_table(countries)
    table.write_parquet(GRADIENTS)
    written = [GRADIENTS]
    joint = mics_joint()
    if joint is not None:
        MICS_JOINT.write_text(json.dumps(joint, indent=1))
        written.append(MICS_JOINT)
        report["mics_joint"] = {
            b: {"births": v["births"], "deaths": v["deaths"],
                "coef": {k: round(c, 3) for k, c in v["coef"].items()},
                "se": {k: round(s, 3) for k, s in v["se"].items()}}
            for b, v in joint["bands"].items()
        }  # fmt: skip
    basis_counts = table.select(pl.col("basis").list.get(0)).to_series().value_counts()
    report["basis_under1"] = dict(basis_counts.iter_rows())
    (OUT_DIR / "report.json").write_text(json.dumps(report, indent=1, default=float))
    for p in written:
        print(f"wrote {p}")
    return written
