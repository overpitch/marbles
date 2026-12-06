import numpy as np
import polars as pl

from marbles_pipeline.build import _schooling_block
from marbles_pipeline.schooling import run


def _table(rho: float, p_par: list[float], p_child: list[float], n: int, seed: int) -> np.ndarray:
    """Counts of a sample from a bivariate normal cut at the given shares."""
    rng = np.random.default_rng(seed)
    z = rng.multivariate_normal([0, 0], [[1, rho], [rho, 1]], size=n)
    cuts_p = np.quantile(rng.standard_normal(10**6), np.cumsum(p_par)[:-1])
    cuts_c = np.quantile(rng.standard_normal(10**6), np.cumsum(p_child)[:-1])
    a, b = np.searchsorted(cuts_p, z[:, 0]), np.searchsorted(cuts_c, z[:, 1])
    out = np.zeros((len(p_par), len(p_child)))
    np.add.at(out, (a, b), 1)
    return out


def test_polychoric_recovers_the_correlation_with_heavy_ties():
    # Most parents in the lowest level, as for many countries' 1950s cohorts.
    for rho in (0.0, 0.4, 0.7):
        t = _table(rho, [0.85, 0.08, 0.04, 0.02, 0.01], [0.5, 0.2, 0.1, 0.1, 0.1], 20000, 1)
        est, se = run.polychoric(t, 20000)
        assert abs(est - rho) < 4 * se + 0.01
        assert 0 < se < 0.05


def test_polychoric_drops_empty_levels():
    t = _table(0.5, [0.5, 0.3, 0.2, 0.0, 0.0], [0.2, 0.2, 0.2, 0.2, 0.2], 10000, 2)
    est, _ = run.polychoric(t, 10000)
    assert abs(est - 0.5) < 0.05


def test_rho_series_interpolates_and_widens_after_the_last_cohort():
    rho, sd = run.rho_series([(1950, 0.4, 0.02), (1980, 0.6, 0.02)], range(1950, 2027))
    assert rho[0] == 0.4  # before the 1955 midpoint: held
    assert rho[1970 - 1950] == round(0.4 + 0.2 * 15 / 30, 4)
    assert rho[-1] == 0.6
    assert sd[1985 - 1950] == 0.02
    assert abs(sd[-1] - (0.02**2 + 0.1**2) ** 0.5) < 1e-4


def test_cohort_shares_read_at_ages_30_to_34():
    rows = []
    for year in range(1950, 2101, 5):
        for sex in ("female", "male"):
            # The share with no schooling falls by 0.01 a year.
            none = max(0.0, 0.9 - 0.01 * (year - 1950))
            for level, share in enumerate([none, 1 - none, 0, 0, 0, 0]):
                rows.append(("AAA", sex, year, 30, level, share))
    wcde = pl.DataFrame(rows, schema=["iso3", "sex", "year", "age", "level", "share"],
                        orient="row")  # fmt: skip
    shares, base_only = run.cohort_shares(wcde, range(1950, 1961))
    assert base_only == []
    # Born 1950: read in 1982, between the 1980 (0.6) and 1985 (0.55) tables.
    assert abs(shares["AAA"]["female"][0][0] - 0.58) < 1e-9


def test_schooling_block_widens_borrowed_and_base_year_margins():
    entry = {
        "female": [[1, 0, 0, 0, 0, 0]] * 3,
        "male": [[1, 0, 0, 0, 0, 0]] * 3,
        "rho": [0.5] * 3,
        "rhoSd": [0.05] * 3,
        "rhoBasis": "region",
    }
    table = {"start": 1950, "end": 1952, "readOffset": 32, "firstProjected": 1989,
             "countries": {"AAA": {**entry, "sharesBasis": "country"},
                           "BBB": {**entry, "sharesBasis": "region"},
                           "CCC": {**entry, "sharesBasis": "base-year"}}}  # fmt: skip
    a = _schooling_block(table, "AAA", 1950, 1952)
    b = _schooling_block(table, "BBB", 1950, 1952)
    c = _schooling_block(table, "CCC", 1951, 1952)
    assert len(c["female"]) == 2
    assert b["logitSd"][0] > c["logitSd"][0] > a["logitSd"][0]
    assert a["basis"] == {"shares": "country", "rho": "region"}
    assert a["uncertainty"]["kind"] == "mixed"
