"""World outlines for the globe card (plan §6.2): Natural Earth 1:50m countries, simplified and
quantized to a compact `world.json` in the data build.

Format: {"v": 1, "scale": S, "countries": [{"iso3", "at": [lon, lat], "rings": [[...], ...]}]}.
Each ring is a flat list of integers, the first point absolute and the rest differences, in
units of 1/S degree. Exterior rings run clockwise and holes anticlockwise (in longitude and
latitude), as d3-geo's spherical polygons expect. `at` is Natural Earth's label point.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

from shapely.geometry import MultiPolygon, Polygon, shape
from shapely.geometry.polygon import orient

from .paths import RAW_DIR
from .sources import SOURCES

SOURCE_ID = "natural-earth-admin0"
RAW = RAW_DIR / SOURCE_ID / "ne_50m_admin_0_countries.geojson"
SCALE = 10  # 0.1 degree
TOLERANCE = 0.25  # degrees
MIN_AREA = 0.5  # square degrees; smaller islands are dropped unless a country has nothing else
# Natural Earth codes that differ from the UN's (WPP) codes the lineup uses.
ALIASES = {"KOS": "XKX", "SDS": "SSD", "PSX": "PSE", "SAH": "ESH"}
# Places Natural Earth's 1:50m countries draw as part of another country (or leave out):
# a point only, [lon, lat].
POINTS = {
    "BES": [-68.3, 12.2],
    "GIB": [-5.4, 36.1],
    "GLP": [-61.6, 16.2],
    "GUF": [-53.1, 3.9],
    "MTQ": [-61.0, 14.6],
    "MYT": [45.2, -12.8],
    "REU": [55.5, -21.1],
    "TKL": [-171.8, -9.2],
}


def _code(props: dict[str, Any]) -> str:
    for k in ("ISO_A3", "ISO_A3_EH", "ADM0_A3"):
        v = props.get(k)
        if v and v != "-99":
            return str(ALIASES.get(v, v))
    return str(props["ADM0_A3"])


def _polygons(geom: Any) -> list[Polygon]:
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    return []


def _ring(coords: Any, *, exterior: bool = True) -> list[int] | None:
    """Quantized, difference-encoded ring; None if rounding collapsed it or turned it over
    (a turned-over exterior would cover the rest of the globe)."""
    pts: list[tuple[int, int]] = []
    for x, y in coords:
        q = (round(x * SCALE), round(y * SCALE))
        if not pts or q != pts[-1]:
            pts.append(q)
    if len(pts) < 4:
        return None
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:], strict=False))
    if (area >= 0) if exterior else (area <= 0):
        return None
    out = [pts[0][0], pts[0][1]]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:], strict=False):
        out += [x1 - x0, y1 - y0]
    return out


def world() -> dict[str, Any]:
    """Outlines of every country (the globe shows them all, whatever the build's lineup), and
    a point for the places Natural Earth draws within another country."""
    features = json.loads(RAW.read_text())["features"]
    by_code: dict[str, dict[str, Any]] = {}
    for f in features:
        code = _code(f["properties"])
        # Keep the larger of duplicates.
        if code in by_code and (shape(f["geometry"]).area <= shape(by_code[code]["geometry"]).area):
            continue
        by_code[code] = f
    countries: list[dict[str, Any]] = [
        {"iso3": c, "at": at, "rings": []} for c, at in POINTS.items() if c not in by_code
    ]
    for iso3, f in sorted(by_code.items()):
        p = f["properties"]
        polys = _polygons(shape(f["geometry"]).simplify(TOLERANCE, preserve_topology=True))
        polys.sort(key=lambda g: -g.area)
        keep = [g for k, g in enumerate(polys) if k == 0 or g.area >= MIN_AREA]
        rings: list[list[int]] = []
        for g in keep:
            g = orient(g, sign=-1.0)  # exterior clockwise
            outer = _ring(g.exterior.coords)
            if outer is None:
                continue
            rings.append(outer)
            for r in g.interiors:
                q = _ring(r.coords, exterior=False)
                if q:
                    rings.append(q)
        countries.append(
            {"iso3": iso3, "at": [round(p["LABEL_X"], 1), round(p["LABEL_Y"], 1)], "rings": rings}
        )
    return {"v": 1, "scale": SCALE, "countries": countries}


def write(out_dir: Path, iso3s: list[str]) -> None:
    """Writes world.json into a data build; fails if a lineup country has no place on it."""
    w = world()
    have = {c["iso3"] for c in w["countries"]}
    missing = [c for c in iso3s if c not in have]
    if missing:
        raise RuntimeError(f"world.json: no outline or point for {missing}")
    (out_dir / "world.json").write_text(json.dumps(w, separators=(",", ":")))


def add_to_build(out_dir: Path) -> Path:
    """Adds world.json to an existing data build: the file, its shard entry and its source."""
    manifest_path = out_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    core = json.loads((out_dir / "core.json").read_text())
    write(out_dir, [c["iso3"] for c in core["countries"]])
    data = (out_dir / "world.json").read_bytes()
    manifest["shards"]["world.json"] = {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    manifest["shards"] = dict(sorted(manifest["shards"].items()))
    if not any(s["id"] == SOURCE_ID for s in manifest["sources"]):
        manifest["sources"].append(SOURCES[SOURCE_ID].manifest_entry())
    manifest_path.write_text(json.dumps(manifest, separators=(",", ":"), ensure_ascii=False))
    return out_dir / "world.json"
