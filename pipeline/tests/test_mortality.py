"""Mortality gradients: recovery of known gradients from synthetic data (no registered
microdata in tests)."""

from __future__ import annotations

import math

import numpy as np
import polars as pl
import pytest

from marbles_pipeline.mortality import gradients, mics_model


def test_survey_slope_recovers_a_log_linear_gradient() -> None:
    g = 0.9
    rates = [50 * math.exp(g * (0.5 - gradients.rank_midpoint(q))) for q in range(1, 6)]
    est = gradients.survey_slope(rates, [r * 0.8 for r in rates], [r * 1.2 for r in rates],
                                 [1, 2, 3, 4, 5])  # fmt: skip
    assert est is not None
    assert est.g == pytest.approx(g, abs=1e-9)
    assert est.var > 0
    # Poorest to richest fifth: exp(0.8 g).
    assert rates[0] / rates[4] == pytest.approx(math.exp(0.8 * g))


def test_survey_slope_needs_four_usable_rates() -> None:
    assert gradients.survey_slope([10, 0, 0, 8, 5], [5] * 5, [15] * 5, [1, 2, 3, 4, 5]) is None


def test_country_gradients_shrink_and_fill_gaps() -> None:
    rows = []
    for iso3, g, var in [("AAA", 1.0, 0.01), ("BBB", 0.5, 0.01), ("CCC", 0.8, 0.01),
                         ("DDD", 2.0, 1.0)]:  # fmt: skip
        for band in gradients.BANDS:
            rows += [{"survey_id": f"{iso3}{y}", "band": band, "iso3": iso3, "year": y,
                      "g": g, "var": var} for y in (2000, 2010)]  # fmt: skip
    slopes = pl.DataFrame(rows)
    regions = {"AAA": "R1", "BBB": "R1", "CCC": "R1", "DDD": "R1", "EEE": "R1", "FFF": "R2"}
    table, report = gradients.country_gradients(slopes, regions, sorted(regions))
    inf = {r["iso3"]: r for r in table.filter(pl.col("band") == "infant").iter_rows(named=True)}
    # Precise countries keep their own gradient; the noisy one is pulled toward the region.
    assert inf["AAA"]["g"] == pytest.approx(1.0, abs=0.05)
    assert inf["DDD"]["basis"] == "country"
    assert 0.8 < inf["DDD"]["g"] < 2.0
    # No survey: the region's mean, with the between-country spread as uncertainty.
    assert inf["EEE"]["basis"] == "region"
    assert inf["FFF"]["basis"] == "pooled"  # region with too few surveyed countries
    assert inf["EEE"]["sd"] > inf["AAA"]["sd"]
    assert report["infant"]["countries"] == 4


def _synthetic_births(n: int, seed: int = 1) -> pl.DataFrame:
    """Births with known hazards (the same at every age): the rate depends on wealth, rural
    and mother's level."""
    rng = np.random.default_rng(seed)
    q = rng.integers(1, 6, n)
    urban = rng.random(n) < 0.4
    edu = rng.choice(["none", "primary", "secondary", "higher"], n)
    x = 0.5 - (q - 0.5) / 5
    log_rate = math.log(0.004) + 0.7 * x + 0.3 * (~urban) + np.select(
        [edu == "secondary", edu == "higher"], [-0.2, -0.5], 0.0)  # fmt: skip
    age_now = rng.integers(0, 120, n)  # months since birth at interview
    t_death = rng.exponential(1 / np.exp(log_rate))
    died = t_death < age_now
    icmc = 2020 * 12 + 6
    bcmc = icmc - age_now
    return pl.DataFrame({
        "survey_id": np.where(rng.random(n) < 0.5, "AAA2020MICS6", "BBB2020MICS6"),
        "cluster": rng.integers(0, 400, n),
        "weight": np.ones(n),
        "interview_year": np.full(n, 2020), "interview_month": np.full(n, 6),
        "child_birth_year": (bcmc - 1) // 12, "child_birth_month": (bcmc - 1) % 12 + 1,
        "alive": ~died,
        "age_at_death_months": pl.Series(np.floor(t_death)).cast(pl.Int16)
        .zip_with(pl.Series(died), pl.Series([None] * n, dtype=pl.Int16)),
        "wealth_quintile": q, "urban": urban, "mother_edu": edu,
    })  # fmt: skip


def test_poisson_model_recovers_the_infant_gradients() -> None:
    fit = mics_model.fit(_synthetic_births(150_000))
    inf = fit["bands"]["infant"]
    for term, true in [("wealth", 0.7), ("rural", 0.3), ("mother_primary", 0.0),
                       ("mother_secondary", -0.2), ("mother_higher", -0.5)]:  # fmt: skip
        assert abs(inf["coef"][term] - true) < 4 * inf["se"][term], term
    assert inf["deaths"] > 1000
    # Exposure is censored at the interview: no band gets more months than were lived.
    rows = mics_model.exposure_rows(_synthetic_births(2000))
    assert rows.filter(pl.col("band") == "infant")["months"].max() <= 12
    assert rows.filter(pl.col("band") == "child")["months"].max() <= 48


def test_public_builds_refuse_microdata_tables(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import json

    from marbles_pipeline.build import _check_public

    (tmp_path / "country").mkdir()
    shard = {"hands": None, "mortality": {"hand": None}}
    (tmp_path / "country" / "AAA.json").write_text(json.dumps(shard))
    _check_public(tmp_path, {"sources": [{"id": "wpp2024-lifetables"}]})
    with pytest.raises(RuntimeError, match="mics-AAA2020MICS6"):
        _check_public(tmp_path, {"sources": [{"id": "mics-AAA2020MICS6"}]})
    shard["mortality"] = {"hand": {"coef": []}}
    (tmp_path / "country" / "BBB.json").write_text(json.dumps(shard))
    with pytest.raises(RuntimeError, match="BBB.json"):
        _check_public(tmp_path, {"sources": []})
