"""The stable admin-1 set: present-day first-level divisions from Natural Earth (public
domain, 1:10m admin-1 states and provinces, v5.1.2).

One row per division, keyed by a readable id (``NGA-lagos``). Natural Earth's own country codes
are mapped to the UN's (``NE_COUNTRY``), and units it files under a country that the UN lists
separately (France's overseas departments, Tokelau) go to that place. Where Natural Earth's units
sit below the first level, they are merged into it (``REGROUP``: Italy's provinces into its
regions, the United Kingdom's counties into its four nations …). Places Natural Earth does not
divide get one whole-country unit (``BES-all``).

Natural Earth 5.1.2 predates some reforms: Kenya's 47 counties (2013), the Democratic Republic
of the Congo's 26 provinces (2015) and Ghana's 16 regions (2018) appear as the earlier
divisions. The crosswalks place survey regions by area either way.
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

from ..fetch import source_dir
from ..paths import INTERIM_DIR

SOURCE_ID = "natural-earth-admin1"
FILE = "ne_10m_admin_1_states_provinces.geojson"
LICENSE = "public domain"
EDITION = "Natural Earth 5.1.2"
GEOD = Geod(ellps="WGS84")

# Natural Earth admin-0 codes that differ from the UN's (WPP) codes.
NE_COUNTRY = {"SDS": "SSD", "PSX": "PSE", "SAH": "ESH", "KOS": "XKX", "ALD": "FIN",
              "CYN": "CYP", "SOL": "SOM", "KAB": "KAZ"}  # fmt: skip
# Countries whose Natural Earth units are below the first level: merged by this property.
REGROUP = {"BFA": "region", "ESP": "region", "FRA": "region", "GIN": "region", "ITA": "region",
           "PHL": "region", "UGA": "region", "MWI": "region", "GBR": "geonunit"}  # fmt: skip
RENAME = {"Dinagat Islands (Region XIII)": "Caraga (Region XIII)", "Canary Is.": "Canary Islands"}

ADMIN1_SCHEMA = {
    "iso3": pl.String,
    "admin1_id": pl.String,
    "name": pl.String,
    "name_alt": pl.String,  # Natural Earth's own name where it differs (for matching)
    "source_shape_id": pl.String,  # Natural Earth adm1_code(s) merged into the unit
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


def unit_country(props: dict[str, Any], countries: set[str]) -> str | None:
    """The UN place a Natural Earth unit belongs to, or None (Antarctica, uninhabited islands,
    bases)."""
    gu = props.get("gu_a3")
    if gu in countries and gu != props["adm0_a3"]:
        return str(gu)
    a = NE_COUNTRY.get(props["adm0_a3"], props["adm0_a3"])
    return a if a in countries else None


def unit_name(props: dict[str, Any], iso3: str) -> tuple[str, str | None]:
    """The first-level division a Natural Earth unit belongs to: its English name (``name_en``,
    which follows current spellings, "Lebap" rather than "Chardzhou") and Natural Earth's own
    ``name`` where that differs (kept for matching survey region labels)."""
    if props["adm0_a3"] == "ALD":
        return "Åland", None
    key = REGROUP.get(iso3)
    if key and props.get(key):
        return RENAME.get(str(props[key]), str(props[key])), None
    name = str(props.get("name_en") or props.get("name") or props["adm1_code"])
    alt = props.get("name")
    return RENAME.get(name, name), (str(alt) if alt and alt != name else None)


def read_units(path: Path, countries: set[str]) -> list[dict[str, Any]]:
    """Natural Earth units merged into the stable admin-1 set, for the given UN places.

    Units are merged where ``REGROUP`` applies, and where Natural Earth splits one division into
    several records of the same name and type. English names that still repeat within a country
    (Moscow city and oblast; Washington state and the District of Columbia) take Natural Earth's
    own name, and failing that the unit's type ("Cork (City)")."""
    units: list[tuple[str, str, str | None, str, dict[str, Any]]] = []
    for f in json.loads(path.read_text())["features"]:
        props = f["properties"]
        iso3 = unit_country(props, countries)
        if iso3 is None or str(props["adm1_code"]).endswith("+99?"):  # unnamed island slivers
            continue
        name, alt = unit_name(props, iso3)
        units.append((iso3, name, alt, str(props.get("type_en") or ""), f))

    def clashes(
        rows: list[tuple[str, str, str | None, str, dict[str, Any]]],
    ) -> set[tuple[str, str]]:
        seen: dict[tuple[str, str], set[tuple[str | None, str]]] = {}
        for iso3, name, alt, kind, f in rows:
            merged = iso3 in REGROUP and alt is None or f["properties"]["adm0_a3"] == "ALD"
            ident = (None, "") if merged else (alt, kind)
            seen.setdefault((iso3, name), set()).add(ident)
        return {k for k, v in seen.items() if len(v) > 1}

    clash = clashes(units)
    units = [(i, alt, name, k, f) if (i, name) in clash and alt else (i, name, alt, k, f)
             for i, name, alt, k, f in units]  # fmt: skip
    clash = clashes(units)
    units = [(i, f"{name} ({k})", alt, k, f) if (i, name) in clash and k else (i, name, alt, k, f)
             for i, name, alt, k, f in units]  # fmt: skip

    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    alts: dict[tuple[str, str], str | None] = {}
    for iso3, name, alt, _, f in units:
        groups.setdefault((iso3, name), []).append(f)
        alts[(iso3, name)] = alt
    rows: list[dict[str, Any]] = []
    seen: dict[str, int] = {}
    for (iso3, name), feats in sorted(groups.items()):
        geom = shapely.union_all(
            [shapely.make_valid(shapely.geometry.shape(f["geometry"])) for f in feats]
        )
        base = f"{iso3}-{slug(name)}"
        seen[base] = seen.get(base, 0) + 1
        rows.append(
            {
                "iso3": iso3,
                "admin1_id": base if seen[base] == 1 else f"{base}-{seen[base]}",
                "name": name,
                "name_alt": alts[(iso3, name)],
                "source_shape_id": ",".join(sorted(f["properties"]["adm1_code"] for f in feats)),
                "area_km2": area_km2(geom),
                "license": LICENSE,
                "share_alike": False,
                "boundary_year": EDITION,
                "geometry": shapely.to_wkb(geom),
            }
        )
    return rows


def build_admin1(countries: list[str], *, out: Path | None = None) -> pl.DataFrame:
    """Build the admin-1 table for the given ISO3 codes (normally every WPP country)."""
    path = source_dir(SOURCE_ID) / FILE
    if not path.exists():
        raise FileNotFoundError(f"{path} missing; run `marbles-pipeline fetch {SOURCE_ID}`")
    rows = read_units(path, set(countries))
    covered = {r["iso3"] for r in rows}
    for iso3 in sorted(set(countries) - covered):
        rows.append(
            {"iso3": iso3, "admin1_id": f"{iso3}-all", "name": None, "name_alt": None,
             "source_shape_id": None,
             "area_km2": None, "license": None, "share_alike": False, "boundary_year": None,
             "geometry": None}
        )  # fmt: skip
    df = pl.DataFrame(rows, schema=ADMIN1_SCHEMA).sort("iso3", "admin1_id")
    if df["admin1_id"].n_unique() != df.height:
        raise AssertionError("admin1_id is not unique")
    out_path = out or INTERIM_DIR / "geo" / "admin1.parquet"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(out_path)
    return df
