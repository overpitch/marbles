"""`marbles-pipeline ingest …`: read restricted survey files into harmonized parquet.

Inputs and outputs both stay under ``data/restricted`` (gitignored, never shipped):

- ``restricted/dhs/<SurveyId>/``   → ``restricted/harmonized/{births,persons}/<SurveyId>.parquet``
- ``restricted/mics/<UNICEF id>/`` → ``restricted/harmonized/{births,persons}/<SurveyId>.parquet``
- ``restricted/ipums/<extract>/``  → ``restricted/harmonized/persons/IPUMS-<sample>.parquet``
"""

from __future__ import annotations

import re

import polars as pl

from ..fetch import source_dir
from ..geo import dhs_regions
from ..paths import RESTRICTED_DIR
from . import dhs, ipums, mics

HARMONIZED = RESTRICTED_DIR / "harmonized"


def _write(df: pl.DataFrame, table: str, survey_id: str) -> None:
    path = HARMONIZED / table / f"{survey_id}.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(path)
    print(f"{table:8} {survey_id}: {df.height:,} rows → {path.relative_to(RESTRICTED_DIR)}")


def ingest_dhs(survey_ids: list[str] | None) -> None:
    root = RESTRICTED_DIR / "dhs"
    folders = sorted(p for p in root.iterdir() if p.is_dir()) if root.exists() else []
    if survey_ids:
        folders = [f for f in folders if f.name in survey_ids]
    if not folders:
        print(f"no DHS survey folders in {root}")
        return
    meta = {r["survey_id"]: r for r in dhs_regions.surveys(verbose=False).iter_rows(named=True)}
    for folder in folders:
        m = meta.get(folder.name)
        if not m:
            raise ValueError(f"{folder.name}: not a DHS API SurveyId (e.g. NG2018DHS)")
        fw = (m["fieldwork_start"], m["fieldwork_end"]) if m["fieldwork_start"] else None
        survey = dhs.DhsSurvey(folder.name, m["iso3"], fw)
        _write(dhs.read_births(folder, survey), "births", survey.survey_id)
        try:
            _write(dhs.read_persons(folder, survey), "persons", survey.survey_id)
        except FileNotFoundError as e:
            print(f"skip persons: {e}")


# UNICEF's catalog ids, which its downloads are named after: MNG_2018_MICS6_v01_M.
MICS_FOLDER = re.compile(r"^(?P<iso3>[A-Z]{3})_(?P<year>\d{4})_MICS(?P<round>\d)")
MICS_ROUNDS = {6, 7}


def ingest_mics(
    folders: list[str] | None,
    iso3: str | None = None,
    fieldwork: tuple[int, int] | None = None,
) -> None:
    root = RESTRICTED_DIR / "mics"
    found = sorted(p for p in root.iterdir() if p.is_dir()) if root.exists() else []
    if folders:
        found = [f for f in found if f.name in folders]
    if not found:
        print(f"no MICS survey folders in {root}")
        return
    for folder in found:
        m = MICS_FOLDER.match(folder.name)
        if not m and not (iso3 and fieldwork):
            raise ValueError(f"{folder.name}: name it as UNICEF does (MNG_2018_MICS6_…), "
                             "or pass --iso3 and --fieldwork")  # fmt: skip
        if m and int(m["round"]) not in MICS_ROUNDS:
            print(f"skip {folder.name}: MICS{m['round']} layout is not supported yet")
            continue
        code = iso3 or (m["iso3"] if m else "")
        year = int(m["year"]) if m else fieldwork[0]  # type: ignore[index]
        survey_id = f"{code}{year}MICS{m['round']}" if m else folder.name
        survey = mics.MicsSurvey(survey_id, code, fieldwork or (year - 1, year + 1))
        print(f"{folder.name} → {survey_id}")
        persons = None
        try:
            persons = mics.read_persons(folder, survey)
            _write(persons, "persons", survey_id)
        except FileNotFoundError as e:
            print(f"  skip persons: {e}")
        try:
            births = mics.read_births(folder, survey)
        except FileNotFoundError:
            print("  skip births: no birth history (bh.sav); this survey did not run that module")
            continue
        if persons is not None:
            births = mics.add_wealth_deciles(births, persons)
            births = mics.mother_edu_from_roster(births, persons)
        _write(births, "births", survey_id)


def iso3_by_numeric() -> dict[int, str]:
    """ISO 3166 numeric → alpha-3, from WPP (whose LocID is the M49/ISO numeric code)."""
    path = source_dir("wpp2024-indicators") / "WPP2024_Demographic_Indicators_Medium.csv.gz"
    df = (
        pl.scan_csv(path, infer_schema_length=20000)
        .filter(pl.col("LocTypeName") == "Country/Area")
        .select("LocID", "ISO3_code")
        .unique()
        .collect()
    )
    return dict(zip(df["LocID"].to_list(), df["ISO3_code"].to_list(), strict=True))


def ingest_ipums(extract: str) -> None:
    folder = RESTRICTED_DIR / "ipums" / extract
    df = ipums.read_persons(ipums.find_extract(folder), iso3_by_numeric())
    for (sid,), part in df.partition_by("survey_id", as_dict=True).items():
        _write(part, "persons", str(sid))
