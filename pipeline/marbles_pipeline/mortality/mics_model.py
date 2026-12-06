"""Child mortality by household wealth, urban/rural and mother's schooling, from MICS birth
histories (the joint gradient used where a survey-based birth hand is drawn).

A Poisson model of deaths over months lived, pooled over the surveys, separately for two age
bands (under 1, and 1 to 4):

    log rate = survey baseline + g * (0.5 - rank) + b_rural * rural + b_m * mother's level

``rank`` is the midpoint of the household's wealth fifth (0.1 ... 0.9), as in the published
gradients (``gradients.py``), so ``g`` is a log relative index of inequality, here adjusted for
urban/rural and the mother's schooling. Births in the ten years before each interview are used,
as in the published DHS rates by background characteristic.

Standard errors are cluster-robust (sandwich, clusters = the survey's sampling clusters), so
they include the design effect of clustered sampling. Only the ten coefficients and their
covariance leave this stage: model estimates over tens of thousands of births, not tables of
respondents.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import polars as pl

BANDS = {"infant": (0, 12), "child": (12, 60)}
WINDOW_MONTHS = 120
EDU_TERMS = ("primary", "secondary", "higher")  # reference: none
TERMS = ("wealth", "rural", *(f"mother_{e}" for e in EDU_TERMS))


def exposure_rows(births: pl.DataFrame) -> pl.DataFrame:
    """One row per birth × age band: months lived in the band and whether the child died in it."""
    b = births.with_columns(
        (pl.col("interview_year").cast(pl.Int32) * 12 + pl.col("interview_month")).alias("icmc"),
        (pl.col("child_birth_year").cast(pl.Int32) * 12 + pl.col("child_birth_month"))
        .alias("bcmc"),
    ).filter(
        pl.col("wealth_quintile").is_not_null()
        & pl.col("mother_edu").is_not_null()
        & pl.col("urban").is_not_null()
        & pl.col("interview_month").is_not_null()
        & pl.col("child_birth_month").is_not_null()
    )  # fmt: skip
    b = b.with_columns((pl.col("icmc") - pl.col("bcmc")).alias("age_now")).filter(
        pl.col("age_now").is_between(0, WINDOW_MONTHS - 1)
    )
    dead = (~pl.col("alive")) & pl.col("age_at_death_months").is_not_null()
    # Lived until the death (mid-month) or the interview.
    b = b.filter(pl.col("alive") | dead).with_columns(
        pl.when(dead).then(pl.col("age_at_death_months") + 0.5).otherwise(pl.col("age_now"))
        .alias("end"),
    )  # fmt: skip
    frames = []
    for band, (lo, hi) in BANDS.items():
        frames.append(
            b.with_columns(
                pl.lit(band).alias("band"),
                (pl.min_horizontal(pl.col("end"), pl.lit(hi)) - lo).clip(lower_bound=0)
                .alias("months"),
                (dead & pl.col("age_at_death_months").is_between(lo, hi - 1)).alias("died"),
            ).filter(pl.col("months") > 0)
        )  # fmt: skip
    return pl.concat(frames).select(
        "survey_id", "cluster", "weight", "band", "months", "died",
        "wealth_quintile", "urban", "mother_edu",
    )  # fmt: skip


def _design(rows: pl.DataFrame, surveys: list[str]) -> tuple[np.ndarray, list[str]]:
    q = rows["wealth_quintile"].to_numpy().astype(float)
    cols = [0.5 - (q - 0.5) / 5, (~rows["urban"].to_numpy()).astype(float)]
    edu = rows["mother_edu"].cast(pl.String).to_numpy()
    cols += [(edu == e).astype(float) for e in EDU_TERMS]
    sid = rows["survey_id"].to_numpy()
    cols += [(sid == s).astype(float) for s in surveys]
    return np.column_stack(cols), [*TERMS, *surveys]


def poisson_fit(x: np.ndarray, y: np.ndarray, exposure: np.ndarray, w: np.ndarray,
                cluster: np.ndarray, iters: int = 50) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """Weighted Poisson regression with log exposure offset; cluster-robust covariance."""
    off = np.log(exposure)
    beta = np.zeros(x.shape[1])
    rate0 = np.sum(w * y) / np.sum(w * exposure)
    if rate0 <= 0:
        raise ValueError("no deaths in this age band: the model cannot be fitted")
    beta[len(TERMS) :] = math.log(rate0)  # survey dummies sum to one per row
    for _ in range(iters):
        mu = np.exp(x @ beta + off)
        grad = x.T @ (w * (y - mu))
        info = (x * (w * mu)[:, None]).T @ x
        step = np.linalg.solve(info, grad)
        beta += step
        if np.max(np.abs(step)) < 1e-10:
            break
    mu = np.exp(x @ beta + off)
    bread = np.linalg.inv((x * (w * mu)[:, None]).T @ x)
    score = x * (w * (y - mu))[:, None]
    _, inv = np.unique(cluster, return_inverse=True)
    per_cluster = np.zeros((inv.max() + 1, x.shape[1]))
    np.add.at(per_cluster, inv, score)
    g = per_cluster.shape[0]
    meat = per_cluster.T @ per_cluster * g / (g - 1)
    return beta, bread @ meat @ bread


def fit(births: pl.DataFrame) -> dict[str, Any]:
    """Coefficients and covariance per band, plus the counts behind them."""
    rows = exposure_rows(births)
    surveys = sorted(rows["survey_id"].unique().to_list())
    out: dict[str, Any] = {"surveys": surveys, "terms": list(TERMS), "bands": {}}
    for band in BANDS:
        sub = rows.filter(pl.col("band") == band)
        x, names = _design(sub, surveys)
        cl = (sub["survey_id"] + ":" + sub["cluster"].cast(pl.String)).to_numpy()
        beta, cov = poisson_fit(x, sub["died"].to_numpy().astype(float),
                                sub["months"].to_numpy().astype(float),
                                sub["weight"].to_numpy().astype(float), cl)  # fmt: skip
        k = len(TERMS)
        out["bands"][band] = {
            "coef": dict(zip(TERMS, beta[:k].tolist(), strict=True)),
            "se": dict(zip(TERMS, np.sqrt(np.diag(cov))[:k].tolist(), strict=True)),
            "cov": cov[:k, :k].tolist(),
            "births": sub.height,
            "deaths": int(sub["died"].sum()),
            "baseline_per_1000_months": {
                s: 1000 * math.exp(b) for s, b in zip(names[k:], beta[k:], strict=True)
            },
        }
    return out
