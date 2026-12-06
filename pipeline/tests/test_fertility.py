import math

import numpy as np
import polars as pl

from marbles_pipeline.fertility import run


def _rates(value: float) -> np.ndarray:
    return np.full((run.WPP_LAST - run.WPP_FIRST + 1, len(run.GROUPS)), value)


def test_diagonal_follows_the_cohort() -> None:
    rates = _rates(0.0)
    # 0.1 births per woman per year at ages 20-24, but only in 1985.
    rates[1985 - run.WPP_FIRST, run.GROUPS.index(20)] = 0.1
    d = run._diagonal(rates, 1963)  # aged 22 in 1985
    assert d[run.GROUPS.index(20)] == 0.1 and d.sum() == 0.1
    assert run._diagonal(rates, 1970).sum() == 0.0  # aged 15 in 1985


def test_diagonal_sums_a_constant_schedule() -> None:
    # 0.02 per year at every age 10-54 (45 ages) = 0.9 children.
    assert math.isclose(run._diagonal(_rates(0.02), 2000).sum(), 0.9)


def test_pprs_match_the_mean() -> None:
    a = np.array([1.2, 0.2, -2.6, -3.5, -3.3, -3.0, -2.5, -1.9, -1.8, -1.0])
    b = np.array([1.25, 1.77, 3.0, 3.28, 2.96, 2.6, 2.17, 1.65, 1.4, 0.81])
    for mean in (0.8, 1.6, 2.4, 5.0, 8.0):
        q = run.pprs(a, b, mean)
        assert math.isclose(run.distribution_mean(q), mean, rel_tol=1e-9)
        shares = run.parity_shares(q)
        assert math.isclose(shares.sum(), 1.0) and (shares >= 0).all()


def test_fit_recovers_the_lines() -> None:
    a = np.array([1.2, 0.2, -2.6, -3.5, -3.3, -3.0, -2.5, -1.9, -1.8, -1.0])
    b = np.array([1.25, 1.77, 3.0, 3.28, 2.96, 2.6, 2.17, 1.65, 1.4, 0.81])
    rows = []
    for i, base in enumerate(np.linspace(0.9, 2.1, 40)):
        q = 1 / (1 + np.exp(-(a + b * base)))
        shares = run.parity_shares(q, top=10)
        rows.append({"survey_id": str(i), "iso3": "X", "year": 2000,
                     "mean": float(math.exp(base)), "n": 1000.0,
                     **{f"p{k}": float(s) for k, s in enumerate(shares)}})  # fmt: skip
    fit = run.fit_pprs(pl.DataFrame(rows))
    assert np.allclose(fit["a"], a, atol=1e-6) and np.allclose(fit["b"], b, atol=1e-6)


def test_log_relative_is_against_lower_secondary() -> None:
    tfr = pl.DataFrame({"iso3": ["X"] * 6, "level": list(range(6)),
                        "tfr": [4.0, 3.0, 2.5, 2.0, 1.6, 1.2]})  # fmt: skip
    r = run.log_relative(tfr)["X"]
    assert r[3] == 0.0 and math.isclose(r[0], round(math.log(2.0), 4))
    # A level with no fertility leaves the country to its region.
    bad = tfr.with_columns(pl.when(pl.col("level") == 5).then(0.0).otherwise(pl.col("tfr"))
                           .alias("tfr"))  # fmt: skip
    assert run.log_relative(bad) == {}


def test_log_sd_combines_estimates_and_projections() -> None:
    assert run.log_sd(2.0, 2.0, 2.0, 0.0, 1960) > 0
    assert run.log_sd(2.0, 1.6, 2.5, 0.5, 2000) > run.log_sd(2.0, 2.0, 2.0, 0.5, 2000)
