"""Build the data shards the web app samples from (WPP births, sex ratio, life tables and their
projections, the global wealth scale from ``marbles-pipeline wealth``, birth hands from
``marbles-pipeline hands`` and mortality gradients from ``marbles-pipeline mortality``)."""

from __future__ import annotations

import hashlib
import json
import math
import shutil
from collections.abc import Callable
from itertools import accumulate
from pathlib import Path
from typing import Any

import polars as pl

from . import world
from .adult import SOURCE_ID as SRC_INCOME_MOBILITY
from .adult import persistence
from .fetch import source_dir
from .hands.run import mics_citation
from .names import display_name
from .paths import BUILD_DIR, INTERIM_DIR
from .sources import SOURCES
from .uncertainty import (
    BASIS_ASSUMED_MIGRATION_V2,
    BASIS_FAMILY_V1,
    BASIS_FERTILITY_V1,
    BASIS_SCHOOLING_V1,
    BIRTHS_LOG_SD,
    FERTILITY_GRADIENT_SD,
    MIGRATION_LOGIT_SD,
    PARENTS_MOTHER_AGE,
    PARENTS_RHO,
    PARENTS_RHO_SD,
    Q_LOGIT_SD,
    SCHOOLING_BASE_YEAR_SD,
    SCHOOLING_BORROWED_SD,
    SCHOOLING_LOGIT_SD,
    URBAN_LOGIT_SD,
    basis,
)

SCHEMA_VERSION = 15  # keep in step with packages/engine/src/types.ts
MIN_BIRTH_YEAR = 1950
REPLICATES = 200
Q_SCALE = 10_000_000  # probabilities stored as integers per 10 million
# Significant digits kept for life tables and births: WPP publishes qx to about this precision at
# most ages, and births carry an uncertainty of several percent.
Q_DIGITS = 4
MAX_AGE = 100  # WPP complete life tables: single ages 0..99 and an open 100+ row

WPP_PROJECTED_FROM = 2024  # first WPP 2024 year that is a projection, not an estimate
PROJ_LAST = 2100  # WPP 2024 projections end here
PROJ_STEP = 5  # projected life tables are stored every 5 years and interpolated

SRC_INDICATORS = "wpp2024-indicators"
SRC_LIFETABLES = "wpp2024-lifetables"
SRC_WEALTH = ["pip-lineup", "pip-percentiles", "wid", "maddison-2023", SRC_INDICATORS]
BASIS_ASSUMED_WEALTH_V1 = "assumed-wealth-v1"
WEALTH_TABLE = INTERIM_DIR / "wealth" / "global_percentiles.parquet"
HANDS_DIR = INTERIM_DIR / "hands"
BASIS_SURVEY_SAMPLING_V1 = "survey-sampling-v1"
MORTALITY_DIR = INTERIM_DIR / "mortality"
SRC_GRADIENTS = ["dhs-statcompiler", "broadbent-2026"]
SRC_RURAL = ["dhs-statcompiler", "dhs-statcompiler-family"]
BASIS_MORTALITY_V1 = "mortality-gradients-v1"
MIGRATION_TABLE = INTERIM_DIR / "migration" / "migration.json"
SRC_MIGRATION = ["un-ims2024", "un-ims2020-age", "wpp2024-population", "wb-gbmd"]
SCHOOLING_TABLE = INTERIM_DIR / "schooling" / "schooling.json"
SRC_WIC_BPJ, SRC_WIC_PROJ, SRC_GDIM = ("wic2023-backprojection", "wic2023-projections", "gdim-2023")
SRC_SCHOOLING = [SRC_WIC_BPJ, SRC_WIC_PROJ, SRC_GDIM]
FERTILITY_TABLE = INTERIM_DIR / "fertility" / "fertility.json"
SRC_WPP_FERTILITY, SRC_CEB = "wpp2024-fertility", "dhs-statcompiler-ceb"
FAMILY_TABLE = INTERIM_DIR / "family" / "family.json"
SRC_WUP, SRC_FAMILY_RHO = "wup2025-urban", "dhs-statcompiler-family"
SRC_BIRTHS_WEALTH = "dhs-statcompiler-births"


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


def load_gradients() -> pl.DataFrame:
    path = MORTALITY_DIR / "gradients.parquet"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: run `marbles-pipeline mortality` first")
    return pl.read_parquet(path)


def load_mics_joint() -> dict[str, Any] | None:
    path = MORTALITY_DIR / "mics_joint.json"
    return json.loads(path.read_text()) if path.exists() else None


def _mortality_block(row: dict[str, Any], joint: dict[str, Any] | None,
                     with_hand: bool) -> dict[str, Any]:  # fmt: skip
    """Wealth gradient per age band; under 5, the wealth gradient net of residence and the rural
    rate ratio (for families from the published tables); and, where the country has birth
    hands, the joint under-5 model (wealth, rural, mother's schooling) pooled over the MICS
    surveys."""
    hand = None
    if with_hand and joint is not None:
        bands = [joint["bands"][b] for b in ("infant", "child")]
        hand = {
            "terms": joint["terms"],
            "coef": [[round(b["coef"][k], 4) for k in joint["terms"]] for b in bands],
            "chol": [[[round(v, 5) for v in r] for r in b["chol"]] for b in bands],
            "src": [mics_citation(s)["id"] for s in joint["surveys"]],
        }
    return {
        "bands": [0, 1, 5, 15, 70],
        "wealth": {
            "g": [round(v, 4) for v in row["g"]],
            "sd": [round(v, 4) for v in row["sd"]],
            "basis": row["basis"],
            "shock": row["shock"],
        },
        "hand": hand,
        "rural": {
            "beta": [round(v, 4) for v in row["rural_beta"]],
            "betaSd": [round(v, 4) for v in row["rural_beta_sd"]],
            "rho": [round(v, 4) for v in row["rural_rho"]],
            "rhoSd": [round(v, 4) for v in row["rural_rho_sd"]],
            "basis": row["rural_basis"],
            "shock": [f"rr:rural:{row['iso3']}:{b}" for b in ("infant", "child")],
            "src": SRC_RURAL,
        },
        "uncertainty": basis("mixed", BASIS_MORTALITY_V1),
        "src": SRC_GRADIENTS,
    }


def _q_projection(rows: pl.DataFrame, years: list[int], iso3: str, sex: str) -> list[list[int]]:
    out = []
    for year in years:
        out.extend(_q_matrix(rows, year, year, iso3, sex))
    return out


def load_migration() -> dict[str, Any]:
    if not MIGRATION_TABLE.exists():
        raise FileNotFoundError(f"{MIGRATION_TABLE} is missing: run `marbles-pipeline migration`")
    data: dict[str, Any] = json.loads(MIGRATION_TABLE.read_text())
    return data


def _migration_block(entry: dict[str, Any] | None, available: set[str], start: int,
                     end: int) -> dict[str, Any] | None:  # fmt: skip
    """Share abroad by year × age group and sex, and destinations limited to the countries in
    this build (renormalized), or None if the country has no migrant stock data."""
    if entry is None:
        return None
    dest = entry["dest"]
    keep = [i for i, d in enumerate(dest["iso3"]) if d in available]
    if not keep:
        return None
    share = []
    for row in dest["share"]:
        vals = [row[i] for i in keep]
        tot = sum(vals)
        share.append([round(v / tot, 5) if tot > 0 else 0.0 for v in vals])
    return {
        "years": entry["years"],
        "ageMid": entry["ageMid"],
        "female": entry["female"],
        "male": entry["male"],
        "dest": {"iso3": [dest["iso3"][i] for i in keep], "share": share},
        "logitSd": MIGRATION_LOGIT_SD.series(start, end),
        "uncertainty": basis(basis_id=BASIS_ASSUMED_MIGRATION_V2),
        "src": SRC_MIGRATION,
    }


def load_fertility() -> dict[str, Any]:
    if not FERTILITY_TABLE.exists():
        raise FileNotFoundError(f"{FERTILITY_TABLE} is missing: run `marbles-pipeline fertility`")
    data: dict[str, Any] = json.loads(FERTILITY_TABLE.read_text())
    return data


def _fertility_block(table: dict[str, Any], iso3: str, start: int, end: int) -> dict[str, Any]:
    """Cohort completed fertility (per birth year), its margin and age profile, relative
    fertility by schooling, and the parity progression model."""
    entry = table["countries"][iso3]
    lo, hi = start - table["start"], end - table["start"] + 1
    if lo < 0 or end > table["end"]:
        raise ValueError(f"fertility table covers {table['start']}-{table['end']}")
    return {
        "mean": entry["mean"][lo:hi],
        "logSd": entry["logSd"][lo:hi],
        "projected": entry["projected"][lo:hi],
        "minAge": table["minAge"],
        "lastEstimate": table["lastEstimate"],
        "profile": entry["profile"][lo:hi],
        "logRelative": entry["logRelative"],
        "gradientSd": FERTILITY_GRADIENT_SD,
        "ppr": table["ppr"],
        "basis": {"relative": entry["relativeBasis"]},
        "uncertainty": basis("mixed", BASIS_FERTILITY_V1),
        "meanUncertainty": basis("mixed", BASIS_FERTILITY_V1),
        "src": {
            "mean": [SRC_WPP_FERTILITY],
            "relative": [SRC_WIC_PROJ],
            "shape": [SRC_CEB],
        },
    }


def load_family() -> dict[str, Any]:
    if not FAMILY_TABLE.exists():
        raise FileNotFoundError(f"{FAMILY_TABLE} is missing: run `marbles-pipeline family`")
    data: dict[str, Any] = json.loads(FAMILY_TABLE.read_text())
    return data


def _family_block(table: dict[str, Any], iso3: str, start: int, end: int) -> dict[str, Any]:
    """Urban share and the parents' shares by level, per birth year, with their margins, and
    the correlations that tie urban living and each parent's schooling to household wealth."""
    entry = table["countries"][iso3]
    lo, hi = start - table["start"], end - table["start"] + 1
    if lo < 0 or end > table["end"]:
        raise ValueError(f"family table covers {table['start']}-{table['end']}")
    borrowed = SCHOOLING_BORROWED_SD if entry["parentsBasis"] == "region" else 0.0

    def parents_sd(year: int) -> float:
        base = SCHOOLING_LOGIT_SD.sd(year - PARENTS_MOTHER_AGE)
        return round(math.sqrt(base * base + borrowed * borrowed), 4)

    years = range(start, end + 1)
    return {
        "urban": entry["urban"][lo:hi],
        "urbanLogitSd": URBAN_LOGIT_SD.series(start, end),
        "urbanRho": entry["urbanRho"]["rho"],
        "urbanRhoSd": entry["urbanRho"]["sd"],
        "mothers": entry["mothers"][lo:hi],
        "fathers": entry["fathers"][lo:hi],
        "parentsLogitSd": [parents_sd(y) for y in years],
        "motherRho": entry["motherRho"]["rho"],
        "motherRhoSd": entry["motherRho"]["sd"],
        "fatherRho": entry["fatherRho"]["rho"],
        "fatherRhoSd": entry["fatherRho"]["sd"],
        "parentsRho": PARENTS_RHO,
        "parentsRhoSd": PARENTS_RHO_SD,
        "basis": {
            "urban": entry["urbanBasis"],
            "parents": entry["parentsBasis"],
            "urbanRho": entry["urbanRho"]["basis"],
            "motherRho": entry["motherRho"]["basis"],
            "fatherRho": entry["fatherRho"]["basis"],
        },
        "uncertainty": basis("mixed", BASIS_FAMILY_V1),
        "src": {
            "urban": [SRC_WUP],
            "parents": [SRC_WIC_BPJ, SRC_WIC_PROJ, SRC_WPP_FERTILITY],
            "rho": [SRC_FAMILY_RHO],
        },
    }


def load_schooling() -> dict[str, Any]:
    if not SCHOOLING_TABLE.exists():
        raise FileNotFoundError(f"{SCHOOLING_TABLE} is missing: run `marbles-pipeline schooling`")
    data: dict[str, Any] = json.loads(SCHOOLING_TABLE.read_text())
    return data


def _schooling_block(table: dict[str, Any], iso3: str, start: int, end: int) -> dict[str, Any]:
    """Cohort shares by level (per birth year and sex), their margin, and the parent-child
    correlation (per birth year)."""
    entry = table["countries"][iso3]
    lo, hi = start - table["start"], end - table["start"] + 1
    if lo < 0 or end > table["end"]:
        raise ValueError(f"schooling table covers {table['start']}-{table['end']}")

    def sd(year: int) -> float:
        base = SCHOOLING_LOGIT_SD.sd(year)
        if entry["sharesBasis"] == "region":
            extra = SCHOOLING_BORROWED_SD
        elif entry["sharesBasis"] == "base-year" and year + table["readOffset"] < 2020:
            extra = SCHOOLING_BASE_YEAR_SD
        else:
            extra = 0.0
        return round(math.sqrt(base * base + extra * extra), 4)

    logit_sd = [sd(y) for y in range(start, end + 1)]
    return {
        "readOffset": table["readOffset"],
        "firstProjected": table["firstProjected"],
        "female": entry["female"][lo:hi],
        "male": entry["male"][lo:hi],
        "logitSd": logit_sd,
        "rho": entry["rho"][lo:hi],
        "rhoSd": entry["rhoSd"][lo:hi],
        "basis": {"shares": entry["sharesBasis"], "rho": entry["rhoBasis"]},
        "uncertainty": basis("mixed", BASIS_SCHOOLING_V1),
        "sharesUncertainty": basis("assumed", BASIS_SCHOOLING_V1),
        "src": {
            "reconstruction": [SRC_WIC_BPJ],
            "projection": [SRC_WIC_PROJ],
            "rho": [SRC_GDIM],
        },
    }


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


def load_tfr(start: int, end: int) -> pl.DataFrame:
    """WPP total fertility rate by country and year: iso3, year, tfr."""
    path = source_dir(SRC_INDICATORS) / "WPP2024_Demographic_Indicators_Medium.csv.gz"
    df = pl.read_csv(
        path,
        columns=["ISO3_code", "Location", "LocTypeName", "Time", "TFR"],
        infer_schema_length=20000,
    )
    out: pl.DataFrame = (
        _country_rows(df)
        .filter(pl.col("Time").is_between(start, end))
        .select(
            pl.col("ISO3_code").alias("iso3"),
            pl.col("Time").alias("year"),
            pl.col("TFR").cast(pl.Float64).alias("tfr"),
        )
        .sort("iso3", "year")
    )
    return out


def _births_block(gradient: dict[str, Any] | None, iso3: str, start: int, end: int) -> Any:
    """Births across the country's wealth fifths: the slope per year (see fertility/by_wealth)."""
    if gradient is None or len(gradient["beta"]) != end - start + 1:
        raise ValueError(f"{iso3}: no births-by-wealth slope for every year")
    return {**gradient, "src": [SRC_BIRTHS_WEALTH, SRC_INDICATORS]}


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


def _significant(n: int, digits: int = Q_DIGITS) -> int:
    """``n`` rounded to ``digits`` significant digits (trailing zeros compress well)."""
    if n == 0:
        return 0
    step = 10 ** max(0, len(str(abs(n))) - digits)
    return int(round(n / step) * step)


def write_checksums(out_dir: Path) -> Path:
    """SHA256SUMS of every file in a data build (``sha256sum -c SHA256SUMS`` checks them); the
    manifest lists only paths and sizes, so the app does not download the hashes."""
    files = sorted(p.relative_to(out_dir).as_posix() for p in out_dir.rglob("*")
                   if p.is_file() and p.name != "SHA256SUMS")  # fmt: skip
    lines = [f"{hashlib.sha256((out_dir / f).read_bytes()).hexdigest()}  {f}" for f in files]
    path = out_dir / "SHA256SUMS"
    path.write_text("\n".join(lines) + "\n")
    return path


def _q_matrix(rows: pl.DataFrame, start: int, end: int, iso3: str, sex: str) -> list[list[int]]:
    matrix: list[list[int]] = []
    for year in range(start, end + 1):
        sub = rows.filter(pl.col("year") == year).sort("age")
        ages = sub["age"].to_list()
        if ages != list(range(MAX_AGE + 1)):
            raise ValueError(f"{iso3} {sex} {year}: expected ages 0..{MAX_AGE}, got {len(ages)}")
        q = [min(Q_SCALE, max(0, _significant(round(v * Q_SCALE)))) for v in sub["qx"].to_list()]
        q[MAX_AGE] = Q_SCALE  # open age interval: everyone dies eventually
        matrix.append(q)
    return matrix


# On the wire, the long integer tables (core births by year; life tables by year × age) carry
# differences: births from the year before, life tables from the year before and then from the
# age below. Gzip packs the small, repetitive differences into about two thirds of the bytes;
# the engine decodes them on load (packages/engine/src/data-source.ts).
def _deltas(xs: list[int]) -> list[int]:
    return [xs[0], *(b - a for a, b in zip(xs, xs[1:], strict=False))] if xs else []


def _sums(xs: list[int]) -> list[int]:
    return list(accumulate(xs))


def _encode_table(m: list[list[int]]) -> list[list[int]]:
    if not m:
        return []
    rows = [
        m[0],
        *([b - a for a, b in zip(p, r, strict=True)] for p, r in zip(m, m[1:], strict=False)),
    ]
    return [_deltas(r) for r in rows]


def _decode_table(m: list[list[int]]) -> list[list[int]]:
    out: list[list[int]] = []
    for r in m:
        row = _sums(r)
        out.append([a + b for a, b in zip(out[-1], row, strict=True)] if out else row)
    return out


def _code_tables(
    shard: dict[str, Any], f: Callable[[list[list[int]]], list[list[int]]]
) -> dict[str, Any]:
    return {
        **shard,
        "q": {**shard["q"], "female": f(shard["q"]["female"]), "male": f(shard["q"]["male"])},
        "qProj": {
            **shard["qProj"],
            "female": f(shard["qProj"]["female"]),
            "male": f(shard["qProj"]["male"]),
        },
    }


def encode_country(shard: dict[str, Any]) -> dict[str, Any]:
    return _code_tables(shard, _encode_table)


def decode_country(shard: dict[str, Any]) -> dict[str, Any]:
    return _code_tables(shard, _decode_table)


def _code_core(core: dict[str, Any], f: Callable[[list[int]], list[int]]) -> dict[str, Any]:
    return {**core, "countries": [{**c, "births": f(c["births"])} for c in core["countries"]]}


def encode_core(core: dict[str, Any]) -> dict[str, Any]:
    return _code_core(core, _deltas)


def decode_core(core: dict[str, Any]) -> dict[str, Any]:
    return _code_core(core, _sums)


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False))


GRADES = ("country", "region", "pooled", "base-year", "assumed")


def _weakest(*grades: str) -> str:
    """The least direct of several grades (country, then region, pooled, base-year, assumed)."""
    return max(grades, key=lambda g: GRADES.index(g) if g in GRADES else len(GRADES))


def fidelity_entry(shard: dict[str, Any]) -> dict[str, Any]:
    """What a country's figures rest on, for the methodology page's table (requirements §10.3):

    - ``hand``: first birth year a survey covers (every later one is covered too), or None
      where the family at birth comes from published tables;
    - ``wealth``: [first, last] year resting on PIP's surveys (a survey year, or between two),
      or "modeled" / "donor";
    - ``births``, ``survival``, ``schooling``, ``family``, ``children``, ``adult``: country,
      region, pooled, base-year or assumed (the weakest of a part's fits; for ``adult``, the
      income persistence and the women's and men's schooling correlations it shares with
      ``family``);
    - ``migration``: [first, last] stock year, or None where people born there stay.
    """
    hands = shard.get("hands")
    years = range(shard["startYear"], shard["endYear"] + 1)
    basis = shard["wealth"]["basis"]
    surveys = [y for y, b in zip(years, basis, strict=True) if b in ("survey", "interpolation")]
    fam = shard.get("family")
    mig = shard.get("migration")
    return {
        "hand": min(s["fromYear"] for s in hands["surveys"]) if hands else None,
        "wealth": [surveys[0], surveys[-1]] if surveys
        else ("donor" if "donor" in basis else "modeled"),
        "births": shard["birthsByWealth"]["basis"],
        "survival": shard["mortality"]["wealth"]["basis"][0],
        "schooling": _weakest(*shard["schooling"]["basis"].values()),
        "family": _weakest(*(fam["basis"][k] for k in ("urbanRho", "motherRho", "fatherRho")))
        if fam else None,
        "children": shard["fertility"]["basis"]["relative"],
        "adult": _weakest(shard["adultWealth"]["basis"],
                          *(fam["basis"][k] for k in ("motherRho", "fatherRho")))
        if fam else shard["adultWealth"]["basis"],
        "migration": [mig["years"][0], mig["years"][-1]] if mig else None,
    }  # fmt: skip


RESTRICTED_SOURCES = ("mics-", "unicef-mics", "dhs-microdata", "ipums")


def _check_public(out_dir: Path, manifest: dict[str, Any]) -> None:
    """Refuse to finish a public build that cites or carries registered microdata."""
    bad = [s["id"] for s in manifest["sources"] if s["id"].startswith(RESTRICTED_SOURCES)]
    for p in sorted((out_dir / "country").glob("*.json")):
        shard = json.loads(p.read_text())
        if shard.get("hands") is not None or shard["mortality"].get("hand") is not None:
            bad.append(p.name)
    if bad:
        raise RuntimeError(f"public build carries registered-microdata tables: {bad}")


def build(
    build_id: str,
    reference_year: int,
    countries: list[str] | None = None,
    out: str | None = None,
    public: bool = False,
) -> Path:
    """Write a data build. ``public=True`` leaves out everything derived from registered
    microdata (birth hands, the MICS mortality model), for builds that are released."""
    start, end = MIN_BIRTH_YEAR, reference_year
    out_dir = Path(out) if out else BUILD_DIR / build_id
    if out_dir.exists():
        shutil.rmtree(out_dir)

    ind = load_indicators(start, end)
    lt = load_life_tables(start, end)
    wealth = load_wealth(start, end)
    proj_years = list(range(end - end % PROJ_STEP + PROJ_STEP, PROJ_LAST + 1, PROJ_STEP))
    lt_proj = load_life_tables(proj_years[0], PROJ_LAST).filter(pl.col("year").is_in(proj_years))
    grads = {r["iso3"]: r for r in load_gradients().iter_rows(named=True)}
    joint = None if public else load_mics_joint()
    migration = load_migration()
    schooling = load_schooling()
    fertility = load_fertility()
    family = load_family()
    from .fertility.by_wealth import births_by_wealth
    from .wealth.inputs import load_lineup

    births_gradient = births_by_wealth(load_tfr(start, end), verbose=False)

    lineup_regions = dict(load_lineup().select("iso3", "region").unique().iter_rows())
    adult = persistence(sorted(ind["iso3"].unique().to_list()), lineup_regions)
    if countries:
        ind = ind.filter(pl.col("iso3").is_in(countries))
        lt = lt.filter(pl.col("iso3").is_in(countries))

    available = set(ind["iso3"].unique().to_list())
    core_countries = []
    fidelity: dict[str, Any] = {}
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
                "births": [_significant(b) for b in g["births"].to_list()],
                "src": [SRC_INDICATORS],
            }
        )
        rows = lt.filter(pl.col("iso3") == iso3)
        prows = lt_proj.filter(pl.col("iso3") == iso3)
        hands, cites = (None, []) if public else load_hands(iso3)
        mortality = _mortality_block(grads[iso3], joint, hands is not None)
        if mortality["hand"] is not None:
            cites = cites + [mics_citation(s) for s in joint["surveys"]]  # type: ignore[index]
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
            "qProj": {
                "years": proj_years,
                "female": _q_projection(
                    prows.filter(pl.col("sex") == "female"), proj_years, iso3, "female"
                ),
                "male": _q_projection(
                    prows.filter(pl.col("sex") == "male"), proj_years, iso3, "male"
                ),
            },  # fmt: skip
            "qLogitSd": Q_LOGIT_SD.series(start, end),
            "qUncertainty": basis(),
            "wealth": _wealth_block(wealth.filter(pl.col("iso3") == iso3), start, end, iso3),
            "birthsByWealth": _births_block(births_gradient.get(iso3), iso3, start, end),
            "hands": hands,
            "mortality": mortality,
            "migration": _migration_block(migration.get(iso3), available, start, end),
            "schooling": _schooling_block(schooling, iso3, start, end),
            "fertility": _fertility_block(fertility, iso3, start, end),
            "family": _family_block(family, iso3, start, end),
            "adultWealth": adult[iso3],
            "src": {"srb": [SRC_INDICATORS], "q": [SRC_LIFETABLES]},
        }
        hand_sources.update({c["id"]: c for c in cites})
        fidelity[iso3] = fidelity_entry(shard)
        _write_json(out_dir / "country" / f"{iso3}.json", encode_country(shard))

    _write_json(
        out_dir / "core.json",
        encode_core(
            {
                "schema": SCHEMA_VERSION,
                "startYear": start,
                "endYear": end,
                "birthsLogSd": BIRTHS_LOG_SD.series(start, end),
                "birthsUncertainty": basis(),
                "countries": core_countries,
            }
        ),
    )

    world.write(out_dir, [c["iso3"] for c in core_countries])

    shards = {
        p.relative_to(out_dir).as_posix(): p.stat().st_size for p in sorted(out_dir.rglob("*.json"))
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
        + [SOURCES[s].manifest_entry() for s in SRC_GRADIENTS]
        + [SOURCES[s].manifest_entry() for s in SRC_MIGRATION]
        + [SOURCES[s].manifest_entry() for s in SRC_SCHOOLING]
        + [
            {**SOURCES[SRC_WPP_FERTILITY].manifest_entry(), "projectedFrom": WPP_PROJECTED_FROM},
            SOURCES[SRC_CEB].manifest_entry(),
            SOURCES[SRC_WUP].manifest_entry(),
            SOURCES[SRC_FAMILY_RHO].manifest_entry(),
            SOURCES[SRC_BIRTHS_WEALTH].manifest_entry(),
            SOURCES[SRC_INCOME_MOBILITY].manifest_entry(),
            SOURCES[world.SOURCE_ID].manifest_entry(),
        ]
        + [hand_sources[k] for k in sorted(hand_sources)],
        "shards": shards,
        "fidelity": fidelity,
    }
    if public:
        _check_public(out_dir, manifest)
    _write_json(out_dir / "manifest.json", manifest)
    write_checksums(out_dir)
    print(f"built {build_id}: {len(core_countries)} countries → {out_dir}")
    return out_dir
