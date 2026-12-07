"""Migration shares from synthetic stocks (the real inputs are public, but tests stay small)."""

from __future__ import annotations

import numpy as np
import polars as pl
import pytest

from marbles_pipeline.build import _migration_block
from marbles_pipeline.migration import run

G = 16  # age groups 0-4 ... 75+


def _frames() -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    # 1,000 born in AAA live in BBB; BBB's immigrants are all aged 20-24 (group 4).
    stock = pl.DataFrame({"origin": ["AAA"], "dest": ["BBB"], "sex": ["female"],
                          "year": [2020], "stock": [1000.0]})  # fmt: skip
    foreign = pl.DataFrame({"dest": ["BBB"] * G, "sex": ["female"] * G, "year": [2020] * G,
                            "group": list(range(G)),
                            "stock": [1000.0 if g == 4 else 0.0 for g in range(G)]})  # fmt: skip
    pop = pl.DataFrame({"iso3": ["AAA"] * G + ["BBB"] * G, "year": [2020] * (2 * G),
                        "group": list(range(G)) * 2, "sex": ["female"] * (2 * G),
                        "pop": [9000.0] * G + [5000.0] * G})  # fmt: skip
    return stock, foreign, pop


def test_share_abroad_uses_the_destination_age_profile() -> None:
    sh = run.shares(*_frames())
    aaa = sh.filter((pl.col("origin") == "AAA") & (pl.col("year") == 2020)).sort("group")
    assert aaa["share"][4] == pytest.approx(1000 / (1000 + 9000))
    assert aaa["share"][3] == 0.0
    # BBB's own residents: immigrants are subtracted from the home population.
    bbb = sh.filter((pl.col("origin") == "BBB") & (pl.col("group") == 4))
    assert bbb["home"][0] == pytest.approx(4000)


def test_destinations_are_limited_to_the_build_and_renormalized() -> None:
    dest = {"iso3": ["USA", "XXX", "CAN"], "share": [[0.6, 0.2, 0.2], [0.5, 0.25, 0.25]]}
    entry = {"years": [1990, 2024], "ageMid": [2.5], "female": [[0.1], [0.1]],
             "male": [[0.1], [0.1]], "dest": dest}  # fmt: skip
    block = _migration_block(entry, {"USA", "CAN"}, 1950, 2026)
    assert block is not None
    assert block["dest"]["iso3"] == ["USA", "CAN"]
    assert block["dest"]["share"][0] == pytest.approx([0.75, 0.25])
    assert len(block["logitSd"]) == 2026 - 1950 + 1
    assert _migration_block(entry, {"MEX"}, 1950, 2026) is None
    assert _migration_block(None, {"USA"}, 1950, 2026) is None


def _stocks(rows: list[tuple[str, str, int, float]]) -> pl.DataFrame:
    return pl.DataFrame(
        [(o, d, "female", y, s) for o, d, y, s in rows],
        schema=["origin", "dest", "sex", "year", "stock"],
        orient="row",
    )


def test_early_stocks_take_the_destination_level_within_bounds() -> None:
    un = _stocks([("AAA", "BBB", 1990, 1100.0), ("CCC", "BBB", 1990, 1100.0),
                  ("AAA", "DDD", 1990, 5000.0)])  # fmt: skip
    wb = _stocks([("AAA", "BBB", 1990, 1000.0), ("CCC", "BBB", 1990, 1000.0),
                  ("AAA", "BBB", 1960, 400.0), ("AAA", "DDD", 1990, 1000.0),
                  ("AAA", "DDD", 1960, 300.0)])  # fmt: skip
    out, report = run.early_stock(un, wb)
    got = {(r["dest"], r["year"]): r["stock"] for r in out.iter_rows(named=True)}
    assert got[("BBB", 1960)] == pytest.approx(440.0)  # ratio 1.1, inside the bounds
    assert got[("DDD", 1960)] == pytest.approx(300.0 * run.RATIO_BOUNDS[1])  # 5 is clipped
    assert ("BBB", 1970) not in got  # no World Bank figure, no stock
    assert report["un_1990_stock_within_ratio_bounds"] == pytest.approx(2200 / 7200, abs=1e-3)


def test_early_stocks_of_a_former_country_follow_the_un_1990_split() -> None:
    un = _stocks([("SRB", "DEU", 1990, 300.0), ("MNE", "DEU", 1990, 100.0)])
    wb = _stocks([("SCG", "DEU", 1990, 400.0), ("SCG", "DEU", 1960, 80.0)])
    out, _ = run.early_stock(un, wb)
    got = {r["origin"]: r["stock"] for r in out.iter_rows(named=True)}
    assert got == pytest.approx({"SRB": 60.0, "MNE": 20.0})


def test_flow_shares_follow_growth_and_keep_shrinking_stocks() -> None:
    # Destination 0 holds a large stock that shrinks; destination 1 grows from nothing.
    years = [1960, 1970, 1980]
    stock = np.array([[1000.0, 0.0], [900.0, 300.0], [810.0, 600.0]])
    got = run.flow_shares(years, stock)
    assert got.sum(axis=1) == pytest.approx([1, 1, 1])
    # 1960-1970: turnover 95 to destination 0; growth 300 plus turnover 15 to destination 1.
    assert got[0] == pytest.approx([95 / 410, 315 / 410])
    assert 0 < got[1][0] < got[1][1]
    # No growth anywhere: the moves follow the stock.
    flat = run.flow_shares([1990, 2000], np.array([[300.0, 100.0], [270.0, 90.0]]))
    assert flat[0] == pytest.approx([0.75, 0.25])
