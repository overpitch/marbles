"""Build the data shards the web app samples from (WPP births, sex ratio, life tables, and the
global wealth scale from ``marbles-pipeline wealth``)."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import polars as pl

from .fetch import source_dir
from .names import display_name
from .paths import BUILD_DIR, INTERIM_DIR
from .sources import SOURCES
from .uncertainty import BIRTHS_LOG_SD, Q_LOGIT_SD, basis

SCHEMA_VERSION = 4  # keep in step with packages/engine/src/types.ts
MIN_BIRTH_YEAR = 1950
REPLICATES = 200
Q_SCALE = 10_000_000  # probabilities stored as integers per 10 million
MAX_AGE = 100  # WPP complete life tables: single ages 0..99 and an open 100+ row

WPP_PROJECTED_FROM = 2024  # first WPP 2024 year that is a projection, not an estimate

SRC_INDICATORS = "wpp2024-indicators"
SRC_LIFETABLES = "wpp2024-lifetables"
SRC_WEALTH = ["pip-lineup", "pip-percentiles", "wid", "maddison-2023", SRC_INDICATORS]
BASIS_ASSUMED_WEALTH_V1 = "assumed-wealth-v1"
WEALTH_TABLE = INTERIM_DIR / "wealth" / "global_percentiles.parquet"
HANDS_DIR = INTERIM_DIR / "hands"
BASIS_SURVEY_SAMPLING_V1 = "survey-sampling-v1"


def load_hands(iso3: str) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    """Disclosed birth hands from `marbles-pipeline hands` (None for countries without), and a
    manifest source entry citing each survey they come from."""
    path = HANDS_DIR / f"{iso3}.json"
    if not path.exists():
        return None, []
    data: dict[str, Any] = json.loads(path.read_text())
    cites = [s.pop("cite") for s in data["surveys"]]
    hands = {
        **data,
        "uncertainty": basis(basis_id=BASIS_SURVEY_SAMPLING_V1),
        "src": [c["id"] for c in cites],
    }
    return hands, cites


def load_wealth(start: int, end: int) -> pl.DataFrame:
    if not WEALTH_TABLE.exists():
        raise FileNotFoundError(f"{WEALTH_TABLE} is missing: run `marbles-pipeline wealth` first")
    df = pl.read_parquet(WEALTH_TABLE).filter(pl.col("year").is_between(start, end))
    return df.sort("iso3", "year")


def _wealth_block(rows: pl.DataFrame, start: int, end: int, iso3: str) -> dict[str, Any]:
    from .wealth.model import KNOTS

    if rows["year"].to_list() != list(range(start, end + 1)):
        raise ValueError(f"{iso3}: wealth years incomplete; rebuild `marbles-pipeline wealth`")
    return {
        "ranks": [float(k) for k in KNOTS],
        "gp": [[round(v, 2) for v in r] for r in rows["gp"].to_list()],
        "gpSd": [[round(v, 2) for v in r] for r in rows["gp_sd"].to_list()],
        "basis": rows["basis"].to_list(),
        "uncertainty": basis(basis_id=BASIS_ASSUMED_WEALTH_V1),
        "src": SRC_WEALTH,
    }


def _country_rows(df: pl.DataFrame | pl.LazyFrame) -> Any:
    return df.filter(pl.col("LocTypeName") == "Country/Area")


def load_indicators(start: int, end: int) -> pl.DataFrame:
    path = source_dir(SRC_INDICATORS) / "WPP2024_Demographic_Indicators_Medium.csv.gz"
    df = pl.read_csv(
        path,
        columns=["ISO3_code", "Location", "LocTypeName", "Time", "Births", "SRB"],
        infer_schema_length=20000,
    )
    out: pl.DataFrame = (
        _country_rows(df)
        .filter(pl.col("Time").is_between(start, end))
        .select(
            pl.col("ISO3_code").alias("iso3"),
            pl.col("Location").alias("name"),
            pl.col("Time").alias("year"),
            (pl.col("Births") * 1000).round(0).cast(pl.Int64).alias("births"),
            pl.col("SRB").alias("srb"),
        )
        .sort("iso3", "year")
    )
    return out


def load_life_tables(start: int, end: int) -> pl.DataFrame:
    """Single-age qx for every country, both sexes, start..end. Cached as parquet."""
    cache = INTERIM_DIR / f"wpp2024_qx_{start}_{end}.parquet"
    if cache.exists():
        return pl.read_parquet(cache)
    frames: list[pl.DataFrame] = []
    for sex in ("Female", "Male"):
        for span in ("1950-2023", "2024-2100"):
            path = (
                source_dir(SRC_LIFETABLES)
                / f"WPP2024_Life_Table_Complete_Medium_{sex}_{span}.csv.gz"
            )
            print(f"reading {path.name}")
            df = pl.read_csv(
                path,
                columns=["ISO3_code", "LocTypeName", "Time", "AgeGrpStart", "qx"],
                schema_overrides={"ISO3_code": pl.Utf8, "LocTypeName": pl.Utf8},
                infer_schema_length=20000,
            )
            frames.append(
                _country_rows(df)
                .filter(pl.col("Time").is_between(start, end))
                .select(
                    pl.col("ISO3_code").alias("iso3"),
                    pl.lit(sex.lower()).alias("sex"),
                    pl.col("Time").alias("year"),
                    pl.col("AgeGrpStart").alias("age"),
                    pl.col("qx"),
                )
            )
    out = pl.concat(frames).sort("iso3", "sex", "year", "age")
    cache.parent.mkdir(parents=True, exist_ok=True)
    out.write_parquet(cache)
    return out


def _q_matrix(rows: pl.DataFrame, start: int, end: int, iso3: str, sex: str) -> list[list[int]]:
    matrix: list[list[int]] = []
    for year in range(start, end + 1):
        sub = rows.filter(pl.col("year") == year).sort("age")
        ages = sub["age"].to_list()
        if ages != list(range(MAX_AGE + 1)):
            raise ValueError(f"{iso3} {sex} {year}: expected ages 0..{MAX_AGE}, got {len(ages)}")
        q = [min(Q_SCALE, max(0, round(v * Q_SCALE))) for v in sub["qx"].to_list()]
        q[MAX_AGE] = Q_SCALE  # open age interval: everyone dies eventually
        matrix.append(q)
    return matrix


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False))


def build(
    build_id: str,
    reference_year: int,
    countries: list[str] | None = None,
    out: str | None = None,
) -> Path:
    start, end = MIN_BIRTH_YEAR, reference_year
    out_dir = Path(out) if out else BUILD_DIR / build_id
    if out_dir.exists():
        shutil.rmtree(out_dir)

    ind = load_indicators(start, end)
    lt = load_life_tables(start, end)
    wealth = load_wealth(start, end)
    if countries:
        ind = ind.filter(pl.col("iso3").is_in(countries))
        lt = lt.filter(pl.col("iso3").is_in(countries))

    core_countries = []
    hand_sources: dict[str, dict[str, str]] = {}
    for (iso3,), g in ind.group_by("iso3", maintain_order=True):
        g = g.sort("year")
        years = g["year"].to_list()
        if years != list(range(start, end + 1)):
            raise ValueError(f"{iso3}: indicator years incomplete")
        names = display_name(iso3, g["name"][0])
        core_countries.append(
            {
                "iso3": iso3,
                **names,
                "births": g["births"].to_list(),
                "src": [SRC_INDICATORS],
            }
        )
        rows = lt.filter(pl.col("iso3") == iso3)
        hands, cites = load_hands(iso3)
        shard = {
            "schema": SCHEMA_VERSION,
            "iso3": iso3,
            **names,
            "startYear": start,
            "endYear": end,
            "srb": [round(v, 2) for v in g["srb"].to_list()],
            "q": {
                "scale": Q_SCALE,
                "maxAge": MAX_AGE,
                "female": _q_matrix(
                    rows.filter(pl.col("sex") == "female"), start, end, iso3, "female"
                ),
                "male": _q_matrix(rows.filter(pl.col("sex") == "male"), start, end, iso3, "male"),
            },
            "qLogitSd": Q_LOGIT_SD.series(start, end),
            "qUncertainty": basis(),
            "wealth": _wealth_block(wealth.filter(pl.col("iso3") == iso3), start, end, iso3),
            "hands": hands,
            "src": {"srb": [SRC_INDICATORS], "q": [SRC_LIFETABLES]},
        }
        hand_sources.update({c["id"]: c for c in cites})
        _write_json(out_dir / "country" / f"{iso3}.json", shard)

    _write_json(
        out_dir / "core.json",
        {
            "schema": SCHEMA_VERSION,
            "startYear": start,
            "endYear": end,
            "birthsLogSd": BIRTHS_LOG_SD.series(start, end),
            "birthsUncertainty": basis(),
            "countries": core_countries,
        },
    )

    shards = {}
    for p in sorted(out_dir.rglob("*.json")):
        data = p.read_bytes()
        shards[p.relative_to(out_dir).as_posix()] = {
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
    manifest = {
        "schema": SCHEMA_VERSION,
        "build": build_id,
        "referenceYear": reference_year,
        "minBirthYear": MIN_BIRTH_YEAR,
        "replicates": REPLICATES,
        "sources": [
            {**SOURCES[s].manifest_entry(), "projectedFrom": WPP_PROJECTED_FROM}
            for s in (SRC_INDICATORS, SRC_LIFETABLES)
        ]
        + [SOURCES[s].manifest_entry() for s in SRC_WEALTH if s != SRC_INDICATORS]
        + [hand_sources[k] for k in sorted(hand_sources)],
        "shards": shards,
    }
    _write_json(out_dir / "manifest.json", manifest)
    print(f"built {build_id}: {len(core_countries)} countries → {out_dir}")
    return out_dir
