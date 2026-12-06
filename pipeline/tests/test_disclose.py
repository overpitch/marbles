import polars as pl
import pytest

from marbles_pipeline.disclose import assert_disclosed, disclose_conditional

LEVELS = [["iso3", "admin1", "urban"], ["iso3", "admin1"], ["iso3"]]


def table(rows: list[tuple[str, str, int, int, int]]) -> pl.DataFrame:
    """rows: (admin1, urban, quintile, n, w)."""
    return pl.DataFrame(
        {
            "iso3": ["NGA"] * len(rows),
            "admin1": [r[0] for r in rows],
            "urban": [r[1] for r in rows],
            "q": [r[2] for r in rows],
            "n": [r[3] for r in rows],
            "w": [float(r[4]) for r in rows],
        }
    )


def test_large_groups_publish_their_own_distribution() -> None:
    df = table([("A", "u", 1, 20, 20), ("A", "u", 2, 20, 60), ("B", "r", 1, 30, 30)])
    out, rep = disclose_conditional(df, table="t", levels=LEVELS, outcome="q")
    a = out.filter(pl.col("admin1") == "A").sort("q")
    assert a["p"].to_list() == [0.25, 0.75]
    assert a["level"].to_list() == [0, 0]
    assert a["n_basis"].to_list() == [40, 40]
    assert rep.published_by_level == {"iso3,admin1,urban": 2}
    assert rep.suppressed == 0
    assert rep.min_published_n == 30


def test_small_groups_fall_back_to_the_nearest_passing_parent() -> None:
    df = table(
        [
            ("A", "u", 1, 30, 30),  # A×urban passes
            ("A", "r", 2, 5, 5),  # A×rural too small → A (35)
            ("B", "r", 1, 10, 10),  # B too small → country
            ("B", "u", 2, 3, 3),
        ]
    )
    out, rep = disclose_conditional(df, table="t", levels=LEVELS, outcome="q")
    ar = out.filter((pl.col("admin1") == "A") & (pl.col("urban") == "r")).sort("q")
    assert ar["level"].unique().to_list() == [1]
    assert ar["p"].to_list() == pytest.approx([30 / 35, 5 / 35])
    b = out.filter(pl.col("admin1") == "B")
    assert b["level"].unique().to_list() == [2]
    assert b["n_basis"].unique().to_list() == [48]
    assert rep.published_by_level == {"iso3,admin1,urban": 1, "iso3,admin1": 1, "iso3": 2}
    # Every finest group gets a full distribution summing to 1.
    sums = out.group_by(["admin1", "urban"]).agg(pl.col("p").sum())
    assert sums["p"].to_list() == pytest.approx([1.0] * 4)


def test_groups_with_no_passing_ancestor_are_suppressed() -> None:
    df = table([("A", "u", 1, 3, 3), ("B", "r", 2, 4, 4)])
    out, rep = disclose_conditional(df, table="t", levels=LEVELS, outcome="q")
    assert out.is_empty()
    assert rep.suppressed == 2


def test_whole_table_level() -> None:
    df = table([("A", "u", 1, 10, 10), ("B", "u", 2, 20, 30)])
    out, rep = disclose_conditional(df, table="t", levels=[["admin1"], []], outcome="q")
    assert rep.published_by_level == {"(all)": 2}
    assert out.filter(pl.col("admin1") == "A").sort("q")["p"].to_list() == [0.25, 0.75]


def test_export_gate() -> None:
    with pytest.raises(ValueError, match="n_basis"):
        assert_disclosed(pl.DataFrame({"p": [0.5]}))
    with pytest.raises(ValueError, match="count columns"):
        assert_disclosed(pl.DataFrame({"p": [0.5], "n_basis": [30], "n": [3]}))
    with pytest.raises(ValueError, match="rests on 10"):
        assert_disclosed(pl.DataFrame({"p": [0.5], "n_basis": [10]}))
    with pytest.raises(ValueError, match="coarser"):
        disclose_conditional(
            table([("A", "u", 1, 30, 30)]), table="t", levels=[["iso3"], ["admin1"]], outcome="q"
        )
