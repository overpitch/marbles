import json
from pathlib import Path

import polars as pl
import pytest
import shapely

from marbles_pipeline.geo.admin1 import area_km2, read_units, slug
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


def _feature(adm0: str, code: str, name: str, x: float, **props: object) -> dict[str, object]:
    box = shapely.box(x, 0, x + 1, 1)
    return {
        "type": "Feature",
        "properties": {"adm0_a3": adm0, "gu_a3": props.pop("gu_a3", adm0), "adm1_code": code,
                       "name": name, "name_en": props.pop("name_en", name), **props},
        "geometry": shapely.geometry.mapping(box),
    }  # fmt: skip


def test_natural_earth_units_map_merge_and_keep_names_apart(tmp_path: Path) -> None:

    feats = [
        # Natural Earth's code for South Sudan; an overseas department filed under France.
        _feature("SDS", "SDS-1", "Juba", 0),
        _feature("FRA", "FRA-1", "Guyane", 1, gu_a3="GUF"),
        # Italy's provinces merge into their region.
        _feature("ITA", "ITA-1", "Milano", 2, region="Lombardia"),
        _feature("ITA", "ITA-2", "Bergamo", 3, region="Lombardia"),
        # One division split into two records: merged. City and county of one name: kept apart.
        _feature("AFG", "AFG-1", "Parwan", 4, type_en="Province"),
        _feature("AFG", "AFG-2", "Parwan", 5, type_en="Province"),
        _feature("IRL", "IRL-1", "Cork", 6, type_en="City"),
        _feature("IRL", "IRL-2", "Cork", 7, type_en="County"),
        # English names that repeat fall back to Natural Earth's own.
        _feature("USA", "USA-1", "Washington", 8),
        _feature("USA", "USA-2", "District of Columbia", 9, name_en="Washington"),
        _feature("ATA", "ATA-1", "Antarctica", 10),
        _feature("COL", "COL+99?", "", 11),
    ]
    path = tmp_path / "ne.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
    rows = read_units(path, {"SSD", "GUF", "FRA", "ITA", "AFG", "IRL", "USA", "COL"})
    got = {(r["iso3"], r["name"]): r["source_shape_id"] for r in rows}
    assert got == {
        ("SSD", "Juba"): "SDS-1",
        ("GUF", "Guyane"): "FRA-1",
        ("ITA", "Lombardia"): "ITA-1,ITA-2",
        ("AFG", "Parwan"): "AFG-1,AFG-2",
        ("IRL", "Cork (City)"): "IRL-1",
        ("IRL", "Cork (County)"): "IRL-2",
        ("USA", "Washington"): "USA-1",
        ("USA", "District of Columbia"): "USA-2",
    }
    assert all(not r["share_alike"] and r["license"] == "public domain" for r in rows)
