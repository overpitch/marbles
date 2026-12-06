"""The stable admin-1 set: present-day first-level divisions from geoBoundaries (gbOpen ADM1).

One row per division, keyed by a readable id (``NGA-lagos``) that survives geoBoundaries
releases as long as the division's name does. Countries and territories that geoBoundaries does
not divide (mostly small territories) get one whole-country unit (``HKG-all``). Licenses are
recorded per country, because they differ (public domain, CC BY, ODbL, CC BY-SA …).
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

import polars as pl
import shapely
from pyproj import Geod

from ..fetch import fetch_url, load_lock, save_lock, source_dir
from ..paths import INTERIM_DIR

INDEX_URL = "https://www.geoboundaries.org/api/current/gbOpen/ALL/ADM1/"
SOURCE_ID = "geoboundaries-adm1"
GEOD = Geod(ellps="WGS84")
SHARE_ALIKE = re.compile(r"ODbL|Open Database License|ShareAlike|BY-SA", re.I)

ADMIN1_SCHEMA = {
    "iso3": pl.String,
    "admin1_id": pl.String,
    "name": pl.String,
    "source_shape_id": pl.String,
    "area_km2": pl.Float64,
    "license": pl.String,
    "share_alike": pl.Boolean,
    "boundary_year": pl.String,
    "geometry": pl.Binary,  # WKB, WGS84 lon/lat; null for whole-country units without geometry
}


def slug(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-") or "unnamed"


def area_km2(geom: shapely.Geometry) -> float:
    area, _ = GEOD.geometry_area_perimeter(geom)
    return abs(area) / 1e6


def fetch_index(*, verbose: bool = True) -> list[dict[str, Any]]:
    lock = load_lock()
    path = fetch_url(f"{SOURCE_ID}/index.json", INDEX_URL, source_dir(SOURCE_ID) / "index.json",
                     lock, verbose=verbose)  # fmt: skip
    save_lock(lock)
    entries: list[dict[str, Any]] = json.loads(path.read_text())
    return entries


def fetch_boundaries(iso3s: list[str] | None = None, *, verbose: bool = True) -> None:
    """Download each country's simplified ADM1 GeoJSON (pinned by snapshot in its URL)."""
    index = fetch_index(verbose=verbose)
    lock = load_lock()
    try:
        for e in index:
            iso3 = e["boundaryISO"]
            if iso3s and iso3 not in iso3s:
                continue
            url = e["simplifiedGeometryGeoJSON"]
            fetch_url(f"{SOURCE_ID}/{iso3}.geojson", url,
                      source_dir(SOURCE_ID) / f"{iso3}.geojson", lock, verbose=verbose)  # fmt: skip
    finally:
        save_lock(lock)


def read_country(path: Path, iso3: str, meta: dict[str, Any]) -> list[dict[str, Any]]:
    features = json.loads(path.read_text())["features"]
    rows: list[dict[str, Any]] = []
    seen: dict[str, int] = {}
    for f in sorted(features, key=lambda f: f["properties"].get("shapeName") or ""):
        props = f["properties"]
        geom = shapely.make_valid(shapely.geometry.shape(f["geometry"]))
        name = props.get("shapeName") or props.get("shapeID")
        base = f"{iso3}-{slug(name)}"
        seen[base] = seen.get(base, 0) + 1
        rows.append(
            {
                "iso3": iso3,
                "admin1_id": base if seen[base] == 1 else f"{base}-{seen[base]}",
                "name": name,
                "source_shape_id": props.get("shapeID"),
                "area_km2": area_km2(geom),
                "license": meta["boundaryLicense"],
                "share_alike": bool(SHARE_ALIKE.search(meta["boundaryLicense"])),
                "boundary_year": meta.get("boundaryYearRepresented"),
                "geometry": shapely.to_wkb(geom),
            }
        )
    return rows


def build_admin1(countries: list[str], *, out: Path | None = None) -> pl.DataFrame:
    """Build the admin-1 table for the given ISO3 codes (normally every WPP country)."""
    index = {e["boundaryISO"]: e for e in fetch_index(verbose=False)}
    rows: list[dict[str, Any]] = []
    for iso3 in sorted(countries):
        path = source_dir(SOURCE_ID) / f"{iso3}.geojson"
        if iso3 in index:
            if not path.exists():
                raise FileNotFoundError(f"{path} missing; run `marbles-pipeline geo fetch`")
            rows.extend(read_country(path, iso3, index[iso3]))
        else:
            rows.append(
                {"iso3": iso3, "admin1_id": f"{iso3}-all", "name": None, "source_shape_id": None,
                 "area_km2": None, "license": None, "share_alike": False, "boundary_year": None,
                 "geometry": None}
            )  # fmt: skip
    df = pl.DataFrame(rows, schema=ADMIN1_SCHEMA)
    if df["admin1_id"].n_unique() != df.height:
        raise AssertionError("admin1_id is not unique")
    path = out or INTERIM_DIR / "geo" / "admin1.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(path)
    return df
