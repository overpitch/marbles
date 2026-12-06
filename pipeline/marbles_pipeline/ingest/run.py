"""`marbles-pipeline ingest …`: read restricted survey files into harmonized parquet.

Inputs and outputs both stay under ``data/restricted`` (gitignored, never shipped):

- ``restricted/dhs/<SurveyId>/``   → ``restricted/harmonized/{births,persons}/<SurveyId>.parquet``
- ``restricted/mics/<SurveyId>/``  → ``restricted/harmonized/births/<SurveyId>.parquet``
- ``restricted/ipums/<extract>/``  → ``restricted/harmonized/persons/IPUMS-<sample>.parquet``
"""

from __future__ import annotations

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


def ingest_mics(survey_id: str, iso3: str, fieldwork: tuple[int, int]) -> None:
    folder = RESTRICTED_DIR / "mics" / survey_id
    _write(mics.read_births(folder, mics.MicsSurvey(survey_id, iso3, fieldwork)), "births",
           survey_id)  # fmt: skip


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
