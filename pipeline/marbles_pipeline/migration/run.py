"""`marbles-pipeline migration`: the share of people born in each country who live abroad, by
sex, age and year, and where they live.

For birth country b, sex s, year t (the UN's stock years, 1990-2024) and 5-year age group g:

    abroad_b(g)  = Σ_d stock(b → d) × agedist_d(g)
    home_b(g)    = population_b(g) − foreign-born_b(g)
    share_b(g)   = abroad_b(g) / (abroad_b(g) + home_b(g))

``agedist_d`` is the age distribution of everyone foreign-born in destination d (the UN
publishes ages by destination, not by origin), from the 2020 release; 2024 uses the 2020
distribution. Where a destination has no age table, the world's migrant age distribution is
used. ``foreign-born_b`` is b's own immigrant stock spread over ages the same way.

Destinations are each one's share of b's emigrants in that year (both sexes), keeping those
that reach ``MIN_DEST`` in any year and renormalizing.

Writes ``data/interim/migration/migration.json`` (one entry per birth country) and
``report.json``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl

from ..paths import INTERIM_DIR
from . import inputs

OUT_DIR = INTERIM_DIR / "migration"
TABLE = OUT_DIR / "migration.json"
MIN_DEST = 0.005
AGE_MID = [a + 2.5 for a in range(0, 75, 5)] + [80.0]
HOME_FLOOR = 0.1  # home population at least this share of residents (guards data mismatches)


def age_profiles(foreign: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """dest, sex, year, group, prof (sums to 1 over groups), with 2024 copied from 2020."""
    world = (
        foreign.group_by("sex", "year", "group").agg(pl.col("stock").sum())
        .with_columns((pl.col("stock") / pl.col("stock").sum().over("sex", "year")).alias("w"))
        .drop("stock")
    )  # fmt: skip
    prof = foreign.with_columns(
        (pl.col("stock") / pl.col("stock").sum().over("dest", "sex", "year")).alias("prof")
    ).drop("stock")
    prof = pl.concat([prof, prof.filter(pl.col("year") == 2020).with_columns(pl.lit(2024)
                      .cast(prof.schema["year"]).alias("year"))])  # fmt: skip
    world = pl.concat([world, world.filter(pl.col("year") == 2020).with_columns(pl.lit(2024)
                       .cast(world.schema["year"]).alias("year"))])  # fmt: skip
    return prof, world


def shares(stock: pl.DataFrame, foreign: pl.DataFrame, pop: pl.DataFrame) -> pl.DataFrame:
    """origin, sex, year, group, abroad, home, share."""
    prof, world = age_profiles(foreign)
    groups = pl.DataFrame({"group": list(range(len(inputs.AGE_GROUPS)))})
    s = (
        stock.join(groups, how="cross")
        .join(prof, on=["dest", "sex", "year", "group"], how="left")
        .join(world, on=["sex", "year", "group"], how="left")
    )
    s = s.with_columns(
        pl.when(pl.col("prof").is_not_null() & pl.col("prof").is_finite())
        .then(pl.col("prof")).otherwise(pl.col("w")).alias("p")
    )  # fmt: skip
    abroad = s.group_by("origin", "sex", "year", "group").agg(
        (pl.col("stock") * pl.col("p")).sum().alias("abroad")
    )
    immig = s.group_by("dest", "sex", "year", "group").agg(
        (pl.col("stock") * pl.col("p")).sum().alias("foreign")
    )
    out = (
        pop.rename({"iso3": "origin"})
        .with_columns(pl.col("year").cast(pl.Int64), pl.col("group").cast(pl.Int64))
        .join(abroad.with_columns(pl.col("year").cast(pl.Int64), pl.col("group").cast(pl.Int64)),
              on=["origin", "sex", "year", "group"], how="left")
        .join(immig.rename({"dest": "origin"}).with_columns(pl.col("year").cast(pl.Int64),
              pl.col("group").cast(pl.Int64)), on=["origin", "sex", "year", "group"], how="left")
        .fill_null(0.0)
        .with_columns(
            pl.max_horizontal(pl.col("pop") - pl.col("foreign"), HOME_FLOOR * pl.col("pop"))
            .alias("home"))
    )  # fmt: skip
    return out.with_columns(
        (pl.col("abroad") / (pl.col("abroad") + pl.col("home"))).fill_nan(0.0).alias("share")
    )


def destinations(stock: pl.DataFrame) -> dict[str, dict[str, Any]]:
    both = stock.group_by("origin", "dest", "year").agg(pl.col("stock").sum())
    both = both.with_columns(
        (pl.col("stock") / pl.col("stock").sum().over("origin", "year")).fill_nan(0.0).alias("d")
    )
    out: dict[str, dict[str, Any]] = {}
    for (origin,), g in both.group_by("origin"):
        keep = g.group_by("dest").agg(pl.col("d").max()).filter(pl.col("d") >= MIN_DEST)
        dests = sorted(keep["dest"].to_list(), key=lambda d: -float(
            g.filter((pl.col("dest") == d) & (pl.col("year") == 2024))["d"].sum()))  # fmt: skip
        rows = []
        for year in inputs.IMS_YEARS:
            gy = g.filter(pl.col("year") == year)
            vals = [float(gy.filter(pl.col("dest") == d)["d"].sum()) for d in dests]
            tot = sum(vals)
            rows.append([round(v / tot, 5) if tot > 0 else 0.0 for v in vals])
        out[str(origin)] = {"iso3": dests, "share": rows}
    return out


def build() -> list[Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stock = inputs.stock_by_origin()
    foreign = inputs.foreign_by_age()
    pop = inputs.population_by_age(inputs.IMS_YEARS)
    sh = shares(stock, foreign, pop)
    dest = destinations(stock)
    table: dict[str, Any] = {}
    report: dict[str, Any] = {"countries": 0, "share_abroad_2024": {}}
    for (origin,), g in sh.group_by("origin"):
        if origin not in dest:
            continue
        entry: dict[str, Any] = {"years": inputs.IMS_YEARS, "ageMid": AGE_MID}
        for sex in inputs.SEXES:
            gs = g.filter(pl.col("sex") == sex)
            entry[sex] = [
                [round(float(v), 5) for v in gs.filter(pl.col("year") == y).sort("group")["share"]]
                for y in inputs.IMS_YEARS
            ]
        entry["dest"] = dest[origin]
        table[str(origin)] = entry
        g24 = g.filter(pl.col("year") == 2024)
        out_, home_ = float(g24["abroad"].sum()), float(g24["home"].sum())
        report["share_abroad_2024"][str(origin)] = round(out_ / (out_ + home_), 4)
    report["countries"] = len(table)
    TABLE.write_text(json.dumps(table, separators=(",", ":")))
    top = sorted(report["share_abroad_2024"].items(), key=lambda kv: -kv[1])
    report["highest"] = top[:15]
    (OUT_DIR / "report.json").write_text(json.dumps(report, indent=1))
    print(f"wrote {TABLE} ({len(table)} countries)")
    return [TABLE]
