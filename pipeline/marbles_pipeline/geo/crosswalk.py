"""Survey region → stable admin-1 crosswalks (plan §5.4).

A respondent recorded in survey region R is placed in admin-1 unit A with probability P(A | R):

- **name**: R's name matches exactly one overlapping admin-1 unit (Nigeria's states, India's
  states): weight 1. Names are trusted over geometry because simplified boundaries from two
  sources disagree most on small units.
- **nests**: one admin-1 unit holds at least ``NESTS_AT`` of R's area: weight 1 there.
- **split**: R spans several units (Nigeria's six zones, Brazil's macro-regions): weights are
  area shares. Population shares would be better; weighting by a population grid is a later
  refinement, and ``match`` marks every row it would change.

Overlaps under ``MIN_SHARE`` of R are treated as slivers from boundary mismatch and dropped, and
the remaining weights are renormalized.
"""

from __future__ import annotations

import polars as pl
import shapely

from .admin1 import area_km2, slug

MIN_SHARE = 0.02
NESTS_AT = 0.95  # a region "nests" if one admin-1 unit holds at least this share of it
NAME_MIN = 0.25  # a name match counts only if that unit holds at least this share of the region

CROSSWALK_SCHEMA = {
    "survey_id": pl.String,
    "region_id": pl.String,
    "level": pl.Int8,
    "label": pl.String,
    "admin1_id": pl.String,
    "weight": pl.Float64,
    "match": pl.String,  # name | nests | split | whole-country
    "coverage": pl.Float64,  # share of the region's area inside any admin-1 unit
}


def crosswalk(regions: pl.DataFrame, admin1: pl.DataFrame) -> pl.DataFrame:
    """``regions`` and ``admin1`` for one country, each with a WKB ``geometry`` column."""
    units = admin1.filter(pl.col("geometry").is_not_null())
    rows: list[dict[str, object]] = []
    if units.is_empty():
        # An undivided country or territory: every region maps to the whole-country unit.
        whole = admin1["admin1_id"][0]
        for r in regions.iter_rows(named=True):
            rows.append({**_ids(r), "admin1_id": whole, "weight": 1.0,
                         "match": "whole-country", "coverage": 1.0})  # fmt: skip
        return pl.DataFrame(rows, schema=CROSSWALK_SCHEMA)

    geoms = shapely.from_wkb(units["geometry"].to_list())
    ids = units["admin1_id"].to_list()
    names = dict(zip(ids, units["name"].to_list(), strict=True))
    alts = (
        dict(zip(ids, units["name_alt"].to_list(), strict=True))
        if "name_alt" in units.columns
        else {}
    )
    tree = shapely.STRtree(geoms)
    for r in regions.iter_rows(named=True):
        g = shapely.from_wkb(r["geometry"])
        total = area_km2(g)
        if total <= 0:
            continue
        shares: dict[str, float] = {}
        for i in tree.query(g, predicate="intersects"):
            inter = shapely.intersection(g, geoms[i])
            if not inter.is_empty:
                shares[ids[i]] = shares.get(ids[i], 0.0) + area_km2(inter) / total
        coverage = sum(shares.values())
        near = [k for k, v in shares.items() if v >= NAME_MIN]
        named = name_match(r["label"], {k: names[k] for k in near}) or name_match(
            r["label"], {k: alts.get(k) for k in near}
        )
        if named:
            rows.append({**_ids(r), "admin1_id": named, "weight": 1.0, "match": "name",
                         "coverage": coverage})  # fmt: skip
            continue
        kept = {k: v for k, v in shares.items() if v >= MIN_SHARE}
        if not kept:
            continue
        top, top_share = max(kept.items(), key=lambda kv: kv[1])
        if top_share / coverage >= NESTS_AT:
            rows.append({**_ids(r), "admin1_id": top, "weight": 1.0, "match": "nests",
                         "coverage": coverage})  # fmt: skip
            continue
        norm = sum(kept.values())
        for admin1_id, share in sorted(kept.items()):
            rows.append({**_ids(r), "admin1_id": admin1_id, "weight": share / norm,
                         "match": "split", "coverage": coverage})  # fmt: skip
    return pl.DataFrame(rows, schema=CROSSWALK_SCHEMA)


def _tokens(name: str) -> set[str]:
    return set(slug(name).split("-")) - {"and", "of", "the", "state", "region", "province"}


def name_match(label: str | None, candidates: dict[str, str | None]) -> str | None:
    """The one candidate admin-1 unit whose name matches ``label``, else None."""
    if not label:
        return None
    want = _tokens(label)
    exact = [k for k, n in candidates.items() if n and slug(n) == slug(label)]
    if len(exact) == 1:
        return exact[0]
    loose = [k for k, n in candidates.items() if n and want and _tokens(n) and
             (want <= _tokens(n) or _tokens(n) <= want)]  # fmt: skip
    return loose[0] if len(loose) == 1 else None


def _ids(r: dict[str, object]) -> dict[str, object]:
    return {k: r[k] for k in ("survey_id", "region_id", "level", "label")}


def summarize(cw: pl.DataFrame) -> dict[str, object]:
    regions = cw.unique(["survey_id", "region_id"])
    by_match = regions.group_by("match").len().sort("match")
    return {
        "surveys": cw["survey_id"].n_unique(),
        "regions": regions.height,
        "unlabelled": int(regions["label"].is_null().sum()),
        "by_match": dict(zip(by_match["match"].to_list(), by_match["len"].to_list(), strict=True)),
        "low_coverage": int((regions["coverage"] < 0.9).sum()),
    }
