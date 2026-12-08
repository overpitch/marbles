"""Tests for the M1 shard builder and the committed fixture build."""

import json
from pathlib import Path

import polars as pl
import pytest

from marbles_pipeline.build import (
    MAX_AGE,
    Q_SCALE,
    SCHEMA_VERSION,
    _q_matrix,
    decode_core,
    decode_country,
    encode_core,
    encode_country,
)

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "data" / "fixture"


def _rows(years: list[int], qx: float) -> pl.DataFrame:
    return pl.DataFrame(
        [
            {"iso3": "XXX", "sex": "female", "year": y, "age": a, "qx": qx}
            for y in years
            for a in range(MAX_AGE + 1)
        ]
    )


def test_q_matrix_quantizes_and_closes_the_open_age_interval() -> None:
    m = _q_matrix(_rows([2000, 2001], 0.0123456789), 2000, 2001, "XXX", "female")
    assert len(m) == 2
    assert all(len(row) == MAX_AGE + 1 for row in m)
    assert m[0][0] == 123500  # 0.0123456789, to four significant digits
    assert m[1][MAX_AGE] == Q_SCALE


def test_q_matrix_rejects_missing_ages() -> None:
    rows = _rows([2000], 0.01).filter(pl.col("age") != 50)
    with pytest.raises(ValueError, match="expected ages"):
        _q_matrix(rows, 2000, 2000, "XXX", "female")


def test_fixture_build_is_consistent() -> None:
    manifest = json.loads((FIXTURE / "manifest.json").read_text())
    core = decode_core(json.loads((FIXTURE / "core.json").read_text()))
    assert manifest["schema"] == core["schema"] == SCHEMA_VERSION
    n_years = core["endYear"] - core["startYear"] + 1
    assert core["endYear"] == manifest["referenceYear"]
    assert len(core["birthsLogSd"]) == n_years
    assert core["birthsUncertainty"]["kind"] in ("assumed", "published")
    source_ids = {s["id"] for s in manifest["sources"]}
    for c in core["countries"]:
        assert len(c["births"]) == n_years
        assert all(b > 0 for b in c["births"])
        assert set(c["src"]) <= source_ids
        shard = decode_country(json.loads((FIXTURE / "country" / f"{c['iso3']}.json").read_text()))
        assert len(shard["srb"]) == n_years
        assert len(shard["qLogitSd"]) == n_years
        assert all(sd > 0 for sd in shard["qLogitSd"])
        for sex in ("female", "male"):
            table = shard["q"][sex]
            assert len(table) == n_years
            for row in table:
                assert len(row) == MAX_AGE + 1
                assert all(0 <= v <= Q_SCALE for v in row)
                assert row[MAX_AGE] == Q_SCALE
    for path in manifest["shards"]:
        assert (FIXTURE / path).exists()


def test_schedules_widen_for_early_and_projected_years() -> None:
    from marbles_pipeline.uncertainty import BIRTHS_LOG_SD, Q_LOGIT_SD

    for sched in (BIRTHS_LOG_SD, Q_LOGIT_SD):
        assert sched.sd(1950) > sched.sd(1970) > sched.sd(1990) == sched.sd(2023)
        assert sched.sd(2024) > sched.sd(2023)
        assert sched.sd(1940) == sched.sd(1950)


def test_fidelity_entry_summarizes_what_each_part_rests_on() -> None:
    from marbles_pipeline.build import fidelity_entry

    shard = {
        "startYear": 1950,
        "endYear": 1954,
        "hands": {"surveys": [{"fromYear": 1990}, {"fromYear": 1975}]},
        "wealth": {"basis": ["backcast", "survey", "interpolation", "survey", "extrapolation"]},
        "birthsByWealth": {"basis": "pooled"},
        "mortality": {"wealth": {"basis": ["region", "region", "assumed"]}},
        "schooling": {"basis": {"shares": "country", "rho": "pooled"}},
        "family": {
            "basis": {
                "urban": "country",
                "urbanRho": "country",
                "motherRho": "assumed",
                "fatherRho": "region",
            }
        },  # fmt: skip
        "fertility": {"basis": {"relative": "country"}},
        "adultWealth": {"basis": "region"},
        "migration": {"years": [1960, 1990, 2024]},
    }
    assert fidelity_entry(shard) == {
        "hand": 1975,
        "wealth": [1951, 1953],
        "births": "pooled",
        "survival": "region",
        "schooling": "pooled",
        "family": "assumed",
        "children": "country",
        "adult": "assumed",  # the mothers' schooling correlation is assumed
        "migration": [1960, 2024],
    }
    shard.update(hands=None, migration=None, wealth={"basis": ["donor"] * 5})
    entry = fidelity_entry(shard)
    assert (entry["hand"], entry["wealth"], entry["migration"]) == (None, "donor", None)


def test_life_tables_keep_four_significant_digits(tmp_path) -> None:
    from marbles_pipeline.build import _significant, write_checksums

    assert _significant(1173526) == 1174000
    assert _significant(315448) == 315400
    assert _significant(9999) == 9999 and _significant(0) == 0
    assert _significant(99995) == 100000
    (tmp_path / "country").mkdir()
    (tmp_path / "core.json").write_text("{}")
    (tmp_path / "country" / "AAA.json").write_text("[]")
    sums = write_checksums(tmp_path).read_text().splitlines()
    assert [line.split("  ")[1] for line in sums] == ["core.json", "country/AAA.json"]
    assert sums[0].split("  ")[0] == (
        "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a"
    )


def test_tables_travel_as_differences() -> None:
    q = [[10, 12, 15, 100], [9, 12, 16, 100], [9, 11, 14, 100]]
    shard = {
        "q": {"scale": 100, "female": q, "male": q[:1]},
        "qProj": {"years": [1], "female": q, "male": []},
    }
    wire = encode_country(shard)
    assert wire["q"]["female"] == [[10, 2, 3, 85], [-1, 1, 1, -1], [0, -1, -1, 2]]
    assert decode_country(wire) == shard
    core = {"countries": [{"iso3": "X", "births": [100, 105, 103]}]}
    assert encode_core(core)["countries"][0]["births"] == [100, 5, -2]
    assert decode_core(encode_core(core)) == core
