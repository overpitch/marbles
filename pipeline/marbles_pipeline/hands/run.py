"""`marbles-pipeline hands`: estimate birth hands from harmonized survey microdata.

A birth hand is the circumstances a drawn person is born into. It is estimated as a chain of
conditional tables, each passed through the disclosure stage (at least 25 respondents behind
every published distribution, with fallback to coarser groups):

1. **Place:** P(survey region × urban | country), from births in the survey's birth history.
2. **Wealth:** P(household wealth decile | region × urban), births again. Deciles split the
   survey's household members into tenths, so births lean to the poorer deciles where poorer
   households have more children.
3. **Mother's education:** P(level | wealth quintile × urban × region), births.
4. **Father's education:** P(level | mother's level × wealth quintile × urban), from children
   under 15 in the household roster who live with both parents. Children not living with their
   father are assumed to have fathers like those who do, given the mother and household.

A chain keeps each table small, so few groups fall below the disclosure threshold, and it keeps
the main dependencies: region → wealth → mother → father. It is a documented simplification of
a full joint table (plan §4.3).

Births in the birth history come from the 15 years before the interview, and each mother's
household, place and education are as reported at the interview. A survey's hand applies to
birth years from 15 years before the survey to the reference year (requirements §10.2); other
years have no hand yet.

Uncertainty: each distribution carries an effective sample size, Kish's from the weights
divided by an assumed design effect of 2 for clustering. The engine perturbs shares like a
Dirichlet draw with that size.

Writes ``data/interim/hands/<ISO3>.json`` (shard-ready, disclosed) and ``report.json``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl

from ..disclose import TableReport, disclose_conditional, write_report
from ..geo import mics_regions
from ..ingest.run import HARMONIZED
from ..ingest.schema import EDU_LEVELS
from ..paths import INTERIM_DIR

OUT_DIR = INTERIM_DIR / "hands"
WINDOW = 15  # years of births before the interview used, and years a hand applies before it
DEFF = 2.0  # assumed design effect of clustered sampling
DECILES = list(range(1, 11))
QUINTILES = list(range(1, 6))


def _weighted_counts(df: pl.DataFrame, keys: list[str], outcome: str) -> pl.DataFrame:
    return df.group_by([*keys, outcome]).agg(
        pl.len().alias("n"),
        pl.col("weight").sum().alias("w"),
        (pl.col("weight") ** 2).sum().alias("w2"),
    )


def _with_empty_groups(
    counts: pl.DataFrame, grid: pl.DataFrame, outcome: str, first: Any
) -> pl.DataFrame:
    """Add zero rows for groups the data lacks, so they fall back to a coarser group."""
    grid = grid.with_columns(pl.col(c).cast(counts.schema[c]) for c in grid.columns)
    absent = grid.join(counts.select(grid.columns).unique(), on=grid.columns, how="anti")
    if absent.is_empty():
        return counts
    zeros = absent.with_columns(
        pl.lit(first).cast(counts.schema[outcome]).alias(outcome),
        pl.lit(0, dtype=counts.schema["n"]).alias("n"),
        pl.lit(0.0).alias("w"),
        pl.lit(0.0).alias("w2"),
    )
    return pl.concat([counts, zeros.select(counts.columns)])


def _dense(
    table: pl.DataFrame, keys: list[str], outcome: str, values: list[Any]
) -> dict[tuple[Any, ...], dict[str, Any]]:
    """Group key → {"p": [share per outcome value], "ess": effective size}."""
    out: dict[tuple[Any, ...], dict[str, Any]] = {}
    for key, g in table.group_by(keys, maintain_order=True):
        shares = dict(zip(g[outcome].to_list(), g["p"].to_list(), strict=True))
        p = [round(float(shares.get(v, 0.0)), 5) for v in values]
        out[tuple(key)] = {"p": p, "ess": round(float(g["ess"][0]) / DEFF, 1)}
    return out


def _grid(**axes: list[Any]) -> pl.DataFrame:
    frames = [pl.DataFrame({k: v}) for k, v in axes.items()]
    df = frames[0]
    for f in frames[1:]:
        df = df.join(f, how="cross")
    return df


def estimate_survey(
    births: pl.DataFrame,
    persons: pl.DataFrame | None,
    reports: list[TableReport],
    places: list[mics_regions.Place] | None = None,
    admin1: list[str | None] | None = None,
) -> dict[str, Any]:
    """One survey's hand. ``places``/``admin1`` default to the survey country's region list."""
    survey_id = births["survey_id"][0]
    iso3 = births["iso3"][0]
    year = int(births["interview_year"].median())  # type: ignore[arg-type]
    places = places if places is not None else mics_regions.places(iso3)
    ids = admin1 if admin1 is not None else mics_regions.admin1_ids(iso3)
    idx = {p.label.casefold(): i for i, p in enumerate(places)}
    place = (
        pl.col("region_label")
        .str.strip_chars()
        .str.to_lowercase()
        .replace_strict({k.lower(): v for k, v in idx.items()}, default=None, return_dtype=pl.Int32)
    )
    b = (
        births.filter(
            (pl.col("interview_year") - pl.col("child_birth_year")).is_between(0, WINDOW - 1)
        )
        .with_columns(
            place.alias("place"),
            pl.col("urban").cast(pl.Int32).alias("urban"),
            pl.col("wealth_decile").cast(pl.Int32).alias("decile"),
            ((pl.col("wealth_decile").cast(pl.Int32) + 1) // 2).alias("quintile"),
            pl.col("mother_edu").cast(pl.String).alias("mother"),
        )
        .filter(pl.col("place").is_not_null() & pl.col("urban").is_not_null())
    )
    if b["place"].null_count():
        raise ValueError(f"{survey_id}: unmatched region labels")
    n_places = len(places)
    cells = _grid(place=list(range(n_places)), urban=[0, 1])

    def run(name: str, df: pl.DataFrame, levels: list[list[str]], outcome: str) -> pl.DataFrame:
        table, report = disclose_conditional(
            df, table=f"{survey_id}:{name}", levels=levels, outcome=outcome, w2_col="w2"
        )
        reports.append(report)
        return table

    # 1. Place: one group (the whole survey).
    b1 = b.with_columns(
        (pl.col("place") * 2 + pl.col("urban")).alias("cell"), pl.lit(1).alias("all")
    )
    t1 = run("place", _weighted_counts(b1, ["all"], "cell"), [["all"]], "cell")
    place_dist = _dense(t1, ["all"], "cell", list(range(2 * n_places)))[(1,)]

    # 2. Wealth decile | place × urban.
    b2 = b.filter(pl.col("decile").is_not_null())
    c2 = _with_empty_groups(_weighted_counts(b2, ["place", "urban"], "decile"), cells, "decile", 1)
    t2 = run("wealth", c2, [["place", "urban"], ["place"], []], "decile")
    wealth = _dense(t2, ["place", "urban"], "decile", DECILES)

    # 3. Mother's education | wealth quintile × urban × place.
    b3 = b.filter(pl.col("quintile").is_not_null() & pl.col("mother").is_not_null())
    g3 = cells.join(
        pl.DataFrame({"quintile": QUINTILES}, schema={"quintile": pl.Int32}), how="cross"
    )
    c3 = _with_empty_groups(
        _weighted_counts(b3, ["place", "urban", "quintile"], "mother"), g3, "mother", "none"
    )
    t3 = run(
        "mother_edu",
        c3,
        [["place", "urban", "quintile"], ["urban", "quintile"], ["quintile"], []],
        "mother",
    )
    mother = _dense(t3, ["place", "urban", "quintile"], "mother", list(EDU_LEVELS))

    # 4. Father's education | mother's education × wealth quintile × urban (household roster).
    if persons is None:
        raise FileNotFoundError(f"{survey_id}: needs the household roster for fathers' education")
    k = persons.filter(
        (pl.col("age") < WINDOW)
        & pl.col("mother_edu").is_not_null()
        & pl.col("father_edu").is_not_null()
        & pl.col("wealth_quintile").is_not_null()
    ).with_columns(
        pl.col("urban").cast(pl.Int32).alias("urban"),
        pl.col("wealth_quintile").cast(pl.Int32).alias("quintile"),
        pl.col("mother_edu").cast(pl.String).alias("mother"),
        pl.col("father_edu").cast(pl.String).alias("father"),
    )
    g4 = _grid(urban=[0, 1], quintile=QUINTILES, mother=list(EDU_LEVELS)).with_columns(
        pl.col("urban").cast(pl.Int32), pl.col("quintile").cast(pl.Int32)
    )
    c4 = _with_empty_groups(
        _weighted_counts(k, ["urban", "quintile", "mother"], "father"), g4, "father", "none"
    )
    t4 = run(
        "father_edu",
        c4,
        [["urban", "quintile", "mother"], ["quintile", "mother"], ["mother"], []],
        "father",
    )
    father = _dense(t4, ["urban", "quintile", "mother"], "father", list(EDU_LEVELS))

    return {
        "id": survey_id,
        "source": str(births["source"][0]),
        "year": year,
        "fromYear": year - WINDOW,
        "places": [
            {"name": p.name, "nameIn": p.name_in, "admin1": a}
            for p, a in zip(places, ids, strict=True)
        ],
        "place": {"p": place_dist["p"], "ess": place_dist["ess"]},
        "wealth": [[wealth[(pi, u)] for u in (0, 1)] for pi in range(n_places)],
        "motherEdu": [
            [[mother[(pi, u, q)] for q in QUINTILES] for u in (0, 1)] for pi in range(n_places)
        ],
        "fatherEdu": [[[father[(u, q, m)] for m in EDU_LEVELS] for q in QUINTILES] for u in (0, 1)],
    }


def build(only: list[str] | None = None) -> list[Path]:
    births_dir = HARMONIZED / "births"
    persons_dir = HARMONIZED / "persons"
    paths = sorted(births_dir.glob("*.parquet")) if births_dir.exists() else []
    if only:
        paths = [p for p in paths if p.stem in only or p.stem[:3] in only]
    by_country: dict[str, list[dict[str, Any]]] = {}
    reports: list[TableReport] = []
    for path in paths:
        births = pl.read_parquet(path)
        if births["source"][0] != "mics":
            print(f"skip {path.stem}: only MICS hands are estimated so far")
            continue
        pp = persons_dir / path.name
        persons = pl.read_parquet(pp) if pp.exists() else None
        survey = estimate_survey(births, persons, reports)
        by_country.setdefault(births["iso3"][0], []).append(survey)
        print(f"{survey['id']}: births {survey['fromYear']}–, {len(survey['places'])} places")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    written = []
    for iso3, surveys in by_country.items():
        out = OUT_DIR / f"{iso3}.json"
        out.write_text(json.dumps({"surveys": sorted(surveys, key=lambda s: s["year"])}))
        written.append(out)
    write_report(reports, OUT_DIR / "report.json")
    return written
