"""Tests for the global wealth scale (M5)."""

import json
from pathlib import Path

import numpy as np
import pytest

from marbles_pipeline.wealth.model import (
    BINS,
    KNOTS,
    gini,
    global_percentiles,
    interpolate_shape,
    lognormal_rel,
    raise_top,
    share_below,
)

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "data" / "fixture"


def test_lognormal_matches_mean_and_median() -> None:
    rel = lognormal_rel(10.0, 6.0, 0.7)
    assert rel.mean() == pytest.approx(1.0, rel=1e-6)
    assert np.all(np.diff(rel) > 0)
    # Median relative to mean is exp(-sigma^2 / 2) = 0.6; the 50th-percentile bins straddle it.
    assert rel[49] < 0.6 < rel[50]


def test_lognormal_falls_back_without_a_usable_median() -> None:
    a = lognormal_rel(10.0, None, 0.7)
    b = lognormal_rel(10.0, 12.0, 0.7)  # median above mean: not log-normal
    assert np.allclose(a, b)


def test_interpolate_shape_blends_between_surveys_and_holds_outside() -> None:
    flat = np.ones(BINS)
    steep = np.linspace(0.1, 1.9, BINS)
    surveys = [(2000, flat), (2010, steep)]
    assert np.allclose(interpolate_shape(1990, surveys), flat)
    assert np.allclose(interpolate_shape(2020, surveys), steep)
    mid = interpolate_shape(2005, surveys)
    assert mid.mean() == pytest.approx(1.0)
    assert np.allclose(mid, (flat + steep) / 2)


def test_raise_top_only_raises() -> None:
    levels = np.ones(BINS)
    raised = raise_top(levels, 0.20)
    assert raised[-1] / raised.sum() == pytest.approx(0.20)
    assert np.allclose(raised[:-1], 1.0)
    assert np.allclose(raise_top(levels, 0.005), levels)  # survey already holds more than 0.5%
    assert np.allclose(raise_top(levels, None), levels)


def test_global_percentiles_of_two_separate_countries() -> None:
    poor = np.linspace(1, 2, BINS)
    rich = np.linspace(10, 20, BINS)
    gp = global_percentiles({"AAA": poor, "BBB": rich}, {"AAA": 3.0, "BBB": 1.0}, KNOTS)
    # Everyone in AAA is poorer than everyone in BBB; AAA holds 75% of people.
    assert gp["AAA"][0] == pytest.approx(0.75 * 0.5 / BINS * 100, abs=1e-9)
    assert gp["AAA"][-1] == pytest.approx(75 - 0.375, abs=1e-9)
    assert gp["BBB"][0] == pytest.approx(75 + 0.125, abs=1e-9)
    assert np.all(np.diff(gp["AAA"]) >= 0) and np.all(np.diff(gp["BBB"]) >= 0)


def test_gini_and_share_below() -> None:
    equal = {"AAA": np.full(BINS, 5.0), "BBB": np.full(BINS, 5.0)}
    pop = {"AAA": 1.0, "BBB": 1.0}
    assert gini(equal, pop) == pytest.approx(0.0, abs=1e-9)
    split = {"AAA": np.full(BINS, 1.0), "BBB": np.full(BINS, 3.0)}
    assert gini(split, pop) == pytest.approx(0.25)
    assert share_below(split, pop, 2.0) == pytest.approx(0.5)


def test_fixture_wealth_scales() -> None:
    core = json.loads((FIXTURE / "core.json").read_text())
    n_years = core["endYear"] - core["startYear"] + 1
    for c in core["countries"]:
        w = json.loads((FIXTURE / "country" / f"{c['iso3']}.json").read_text())["wealth"]
        assert w["ranks"] == [float(k) for k in KNOTS]
        assert len(w["gp"]) == len(w["gpSd"]) == len(w["basis"]) == n_years
        for gp, sd in zip(w["gp"], w["gpSd"], strict=True):
            assert all(0 <= v <= 100 for v in gp)
            assert all(b >= a for a, b in zip(gp, gp[1:], strict=False))
            assert all(v >= 0 for v in sd)
        assert set(w["basis"][: 1981 - core["startYear"]]) <= {"backcast", "donor"}
