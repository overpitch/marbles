"""DHS survey regions: boundaries and names from the public DHS Program API.

Each survey's subnational regions (``RegionID``, level, name, polygon) are fetched once and
cached under ``data/raw/dhs-api/``. Level 1 is normally the region variable in the microdata
(``v024``); level 2, where present, is a finer split (for example Nigeria's states).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl
import shapely

from ..fetch import fetch_url, load_lock, save_lock, source_dir

API = "https://api.dhsprogram.com/rest/dhs"
SOURCE_ID = "dhs-api"

REGION_SCHEMA = {
    "survey_id": pl.String,
    "iso3": pl.String,
    "region_id": pl.String,
    "level": pl.Int8,
    "label": pl.String,
    "geometry": pl.Binary,
}


def _get(key: str, url: str, lock: dict[str, dict[str, str]], verbose: bool) -> Any:
    path = fetch_url(f"{SOURCE_ID}/{key}", url, source_dir(SOURCE_ID) / key, lock,
                     verbose=verbose)  # fmt: skip
    return json.loads(path.read_text())


def surveys(*, verbose: bool = True) -> pl.DataFrame:
    """All DHS Program surveys, with ISO3 codes and fieldwork years."""
    lock = load_lock()
    s = _get("surveys.json", f"{API}/surveys?f=json&perpage=5000", lock, verbose)
    c = _get("countries.json",
             f"{API}/countries?f=json&perpage=1000&returnFields=DHS_CountryCode,ISO3_CountryCode",
             lock, verbose)  # fmt: skip
    save_lock(lock)
    iso = {r["DHS_CountryCode"]: r["ISO3_CountryCode"] for r in c["Data"]}
    rows = [
        {
            "survey_id": r["SurveyId"],
            "iso3": iso.get(r["DHS_CountryCode"]),
            "type": r["SurveyType"],
            "year": int(r["SurveyYear"]),
            "fieldwork_start": int(r["FieldworkStart"][:4]) if r["FieldworkStart"] else None,
            "fieldwork_end": int(r["FieldworkEnd"][:4]) if r["FieldworkEnd"] else None,
        }
        for r in s["Data"]
    ]
    return pl.DataFrame(rows).sort("survey_id")


# Indicators that between them appear in almost every survey (DHS, MIS, AIS), so one small
# request usually names every region.
COMMON_INDICATORS = ",".join([
    "FE_FRTR_W_TFR", "CM_ECMR_C_U5M", "ED_EDUC_W_SEH", "HC_ELEC_H_ELC", "ML_NETP_H_ITN",
    "HA_HIVP_B_HIV", "MA_MBAG_W_B15",
])  # fmt: skip
MAX_FALLBACK_PAGES = 3


def _labels(survey_id: str, wanted: set[str], lock: dict[str, dict[str, str]],
            verbose: bool) -> dict[str, str]:  # fmt: skip
    """Region names, from the survey's subnational indicator rows."""
    labels: dict[str, str] = {}

    def take(d: Any) -> None:
        for r in d["Data"]:
            if r["RegionId"]:
                labels.setdefault(r["RegionId"], r["CharacteristicLabel"].lstrip(".").strip())

    fields = "returnFields=RegionId,CharacteristicLabel"
    take(_get(f"labels/{survey_id}.json",
              f"{API}/data?surveyIds={survey_id}&breakdown=all&indicatorIds={COMMON_INDICATORS}"
              f"&f=json&perpage=5000&{fields}", lock, verbose))  # fmt: skip
    # Fallback: page through all of the survey's subnational rows, up to a limit.
    page, pages = 1, 1
    while not wanted <= set(labels) and page <= min(pages, MAX_FALLBACK_PAGES):
        d = _get(f"labels/{survey_id}-p{page}.json",
                 f"{API}/data?surveyIds={survey_id}&breakdown=subnational&f=json&perpage=5000"
                 f"&page={page}&{fields}", lock, verbose)  # fmt: skip
        pages = int(d.get("TotalPages") or 1)
        take(d)
        page += 1
    return labels


def fetch_regions(survey_id: str, iso3: str, *, verbose: bool = True) -> pl.DataFrame:
    lock = load_lock()
    try:
        url = f"{API}/geometry?surveyIds={survey_id}&f=json&perpage=1000"
        g = _get(f"geometry/{survey_id}.json", url, lock, verbose)
        ids = {r["RegionID"] for r in g["Data"]}
        labels = _labels(survey_id, ids, lock, verbose) if ids else {}
    finally:
        save_lock(lock)
    rows = []
    for r in g["Data"]:
        # Unusable entries: districts the API returns without ids (India), and "Excluded"
        # placeholders for areas the survey did not cover.
        if not r["RegionID"].strip() or r["RegionID"].strip().lower() == "excluded":
            continue
        geom = shapely.make_valid(shapely.from_wkt(r["Coordinates"]))
        rows.append(
            {
                "survey_id": survey_id,
                "iso3": iso3,
                "region_id": r["RegionID"],
                "level": int(r["LevelRank"]),
                "label": labels.get(r["RegionID"]),
                "geometry": shapely.to_wkb(geom),
            }
        )
    return pl.DataFrame(rows, schema=REGION_SCHEMA)


def read_cached_regions(path: Path) -> pl.DataFrame:
    return pl.read_parquet(path)
