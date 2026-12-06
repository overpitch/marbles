import polars as pl
import pytest
import shapely

from marbles_pipeline.geo.admin1 import area_km2, slug
from marbles_pipeline.geo.crosswalk import crosswalk, name_match, summarize


def box(x0: float, y0: float, x1: float, y1: float) -> bytes:
    return shapely.to_wkb(shapely.box(x0, y0, x1, y1))


ADMIN1 = pl.DataFrame(
    {
        "admin1_id": ["XX-west", "XX-east", "XX-capital"],
        "name": ["West", "East", "Capital Territory"],
        "geometry": [box(0, 0, 1, 1), box(1, 0, 2, 1), box(0.9, 0.9, 1.0, 1.0)],
    }
)


def regions(rows: list[tuple[str, str | None, bytes]]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "survey_id": ["XX2020DHS"] * len(rows),
            "region_id": [r[0] for r in rows],
            "level": [1] * len(rows),
            "label": [r[1] for r in rows],
            "geometry": [r[2] for r in rows],
        },
        schema_overrides={"level": pl.Int8},
    )


def test_names_nesting_and_splits() -> None:
    cw = crosswalk(
        regions(
            [
                ("r1", "west", box(0, 0, 0.98, 1)),  # name match despite boundary mismatch
                ("r2", "Zone A", box(1.01, 0.1, 1.9, 0.9)),  # nests in East
                ("r3", "Zone B", box(0.5, 0, 1.5, 1)),  # splits West/East by area
                ("r4", "Capital", box(0.9, 0.9, 1.0, 1.0)),  # loose name match
            ]
        ),
        # Overlaps make the capital a sliver of West too; names settle it.
        ADMIN1,
    )
    by = {r: cw.filter(pl.col("region_id") == r) for r in ["r1", "r2", "r3", "r4"]}
    assert by["r1"]["admin1_id"].to_list() == ["XX-west"]
    assert by["r1"]["match"].to_list() == ["name"]
    assert by["r2"].select("admin1_id", "match").row(0) == ("XX-east", "nests")
    assert by["r3"]["match"].unique().to_list() == ["split"]
    assert by["r3"]["weight"].sum() == pytest.approx(1.0)
    assert by["r4"].select("admin1_id", "match").row(0) == ("XX-capital", "name")
    s = summarize(cw)
    assert s["regions"] == 4
    assert s["by_match"] == {"name": 2, "nests": 1, "split": 1}


def test_undivided_territory() -> None:
    a1 = pl.DataFrame(
        {"admin1_id": ["HKG-all"], "name": [None], "geometry": [None]},
        schema={"admin1_id": pl.String, "name": pl.String, "geometry": pl.Binary},
    )
    cw = crosswalk(regions([("r1", "Hong Kong", box(0, 0, 1, 1))]), a1)
    assert cw.select("admin1_id", "weight", "match").row(0) == ("HKG-all", 1.0, "whole-country")


def test_name_match_rules() -> None:
    assert name_match("FCT Abuja", {"a": "Abuja Federal Capital Territory"}) is None
    assert name_match("Delhi", {"a": "NCT of Delhi", "b": "Haryana"}) == "a"
    assert name_match("North", {"a": "North East", "b": "North West"}) is None
    assert name_match(None, {"a": "X"}) is None


def test_slug_and_area() -> None:
    assert slug("Côte d'Ivoire — Lagunes") == "cote-d-ivoire-lagunes"
    # One degree square at the equator is about 12,300 km².
    assert area_km2(shapely.box(0, 0, 1, 1)) == pytest.approx(12_309, rel=0.01)
