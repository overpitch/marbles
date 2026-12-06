"""Migration shares from synthetic stocks (the real inputs are public, but tests stay small)."""

from __future__ import annotations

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
