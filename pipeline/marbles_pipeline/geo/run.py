"""`marbles-pipeline geo …`: fetch boundaries and build the admin-1 set and DHS crosswalks."""

from __future__ import annotations

import json

import polars as pl

from ..build import load_indicators
from ..fetch import fetch_source
from ..paths import INTERIM_DIR
from ..sources import SOURCES
from . import admin1, dhs_regions
from .crosswalk import crosswalk, summarize

GEO_DIR = INTERIM_DIR / "geo"


def wpp_countries() -> list[str]:
    return sorted(load_indicators(2023, 2023)["iso3"].unique().to_list())


def fetch(countries: list[str] | None) -> None:
    fetch_source(SOURCES[admin1.SOURCE_ID])
    s = dhs_regions.surveys()
    for row in s.iter_rows(named=True):
        if row["iso3"] and (not countries or row["iso3"] in countries):
            dhs_regions.fetch_regions(row["survey_id"], row["iso3"], verbose=False)
    print(f"fetched DHS regions for {s.height if not countries else 'selected'} surveys")


def build(countries: list[str] | None) -> None:
    iso3s = countries or wpp_countries()
    a1 = admin1.build_admin1(iso3s)
    print(f"admin-1: {a1.height} units in {a1['iso3'].n_unique()} countries "
          f"({int(a1['share_alike'].sum())} under share-alike licenses)")  # fmt: skip

    s = dhs_regions.surveys(verbose=False).filter(pl.col("iso3").is_in(iso3s))
    regions, walks = [], []
    for row in s.iter_rows(named=True):
        r = dhs_regions.fetch_regions(row["survey_id"], row["iso3"], verbose=False)
        if r.is_empty():
            continue
        regions.append(r)
        walks.append(crosswalk(r, a1.filter(pl.col("iso3") == row["iso3"])))
    GEO_DIR.mkdir(parents=True, exist_ok=True)
    if regions:
        pl.concat(regions).write_parquet(GEO_DIR / "dhs_regions.parquet")
        cw = pl.concat(walks)
        cw.write_parquet(GEO_DIR / "dhs_crosswalk.parquet")
        summary = {"level1": summarize(cw.filter(pl.col("level") == 1)),
                   "level2": summarize(cw.filter(pl.col("level") == 2))}  # fmt: skip
        (GEO_DIR / "dhs_crosswalk_report.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(f"DHS crosswalk: {json.dumps(summary)}")
    s.write_parquet(GEO_DIR / "dhs_surveys.parquet")
