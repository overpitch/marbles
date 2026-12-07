"""`marbles-pipeline migration`: the share of people born in each country who live abroad, by
sex, age and year, and where they live.

For birth country b, sex s, year t (1960, 1970, 1980 and the UN's stock years 1990-2024) and
5-year age group g:

    abroad_b(g)  = Σ_d stock(b → d) × agedist_d(g)
    home_b(g)    = population_b(g) − foreign-born_b(g)
    share_b(g)   = abroad_b(g) / (abroad_b(g) + home_b(g))

``agedist_d`` is the age distribution of everyone foreign-born in destination d (the UN
publishes ages by destination, not by origin), from the 2020 release; 2024 uses the 2020
distribution and 1960-1980 the 1990 one. Where a destination has no age table, the world's
migrant age distribution is used. ``foreign-born_b`` is b's own immigrant stock spread over
ages the same way.

Stocks before 1990 are the World Bank's (Global Bilateral Migration Database), times the
destination's ratio of the UN's 1990 total to the World Bank's, kept within ``RATIO_BOUNDS``
(the two agree within it for about two thirds of the 1990 stock; the larger gaps are
mostly refugees, whom the World Bank's pairs leave out, and are not carried back). Between 1980
and 1990 the shares are interpolated from one source to the other. The World Bank counts
Serbia and Montenegro, the Netherlands Antilles, Sudan and the Channel Islands as one place
each; their stocks are shared among today's countries as the UN's 1990 stocks are.

Destinations are each one's share of b's emigrants in that year (both sexes), keeping those
that reach ``MIN_DEST`` in any year and renormalizing.

Writes ``data/interim/migration/migration.json`` (one entry per birth country) and
``report.json``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from ..paths import INTERIM_DIR
from . import inputs

OUT_DIR = INTERIM_DIR / "migration"
TABLE = OUT_DIR / "migration.json"
MIN_DEST = 0.005
AGE_MID = [a + 2.5 for a in range(0, 75, 5)] + [80.0]
HOME_FLOOR = 0.1  # home population at least this share of residents (guards data mismatches)
EARLY_YEARS = [y for y in inputs.WB_YEARS if y < inputs.IMS_YEARS[0]]
YEARS = EARLY_YEARS + inputs.IMS_YEARS
# Today's countries (UN) inside one World Bank place; the first listed takes stocks the UN has
# no 1990 pair to share them by.
WB_UNITS = {"SCG": ["SRB", "MNE", "XKX"], "ANT": ["CUW", "SXM", "BES"], "SDN": ["SDN", "SSD"],
            "CHI": ["JEY", "GGY"]}  # fmt: skip
RATIO_BOUNDS = (0.8, 1.25)
SURVIVAL = 0.9  # share of a migrant stock still alive ten years on (for flows)
TURNOVER = 0.1  # moves per decade in proportion to the stock (for flows)


def early_stock(un: pl.DataFrame, wb: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, Any]]:
    """origin, dest, sex, year, stock for ``EARLY_YEARS`` on the UN's places, from the World
    Bank's stocks times the destination's level ratio; and figures for the report."""
    to_unit = {c: u for u, cs in WB_UNITS.items() for c in cs}
    main = {u: cs[0] for u, cs in WB_UNITS.items()}
    known = set(un["origin"].unique()) | set(un["dest"].unique())
    u90 = (
        un.filter(pl.col("year") == 1990)
        .drop("year")
        .with_columns(
            pl.col("origin").replace(to_unit).alias("uo"),
            pl.col("dest").replace(to_unit).alias("ud"),
        )
    )
    keys = ["uo", "ud", "sex"]
    big_u = u90.group_by(keys).agg(pl.col("stock").sum().alias("U"))
    w = wb.rename({"origin": "uo", "dest": "ud"})
    wd90 = (
        w.filter(pl.col("year") == 1990).group_by("ud", "sex")
        .agg(pl.col("stock").sum().alias("Wd90"))
    )  # fmt: skip
    ratio = (
        big_u.group_by("ud", "sex").agg(pl.col("U").sum().alias("Ud"))
        .join(wd90, on=["ud", "sex"])
        .with_columns((pl.col("Ud") / pl.col("Wd90")).alias("raw"))
        .with_columns(pl.col("raw").clip(*RATIO_BOUNDS).fill_nan(1.0).alias("Rd"))
    )  # fmt: skip
    e = (
        w.filter(pl.col("year").is_in(EARLY_YEARS) & (pl.col("stock") > 0))
        .join(ratio.select("ud", "sex", "Rd"), on=["ud", "sex"], how="left")
        .with_columns((pl.col("stock") * pl.col("Rd").fill_null(1.0)).alias("E"))
        .join(big_u, on=keys, how="left")
        .with_columns(pl.col("U").fill_null(0.0))
    )  # fmt: skip
    # Back onto today's places: as the UN's 1990 pairs within the unit pair, else the main one.
    shared = (
        e.filter(pl.col("U") > 0).drop("stock")
        .join(u90, on=keys)
        .select("origin", "dest", "sex", "year", (pl.col("E") * pl.col("stock") / pl.col("U"))
                .alias("stock"))
    )  # fmt: skip
    rest = e.filter(pl.col("U") == 0).select(
        pl.col("uo").replace(main).alias("origin"), pl.col("ud").replace(main).alias("dest"),
        "sex", "year", pl.col("E").alias("stock"),
    )  # fmt: skip
    out = pl.concat([shared, rest]).filter(
        pl.col("origin").is_in(known) & pl.col("dest").is_in(known)
        & (pl.col("origin") != pl.col("dest"))
    ).group_by("origin", "dest", "sex", "year").agg(pl.col("stock").sum())  # fmt: skip
    tot = float(ratio["Ud"].sum())
    inside = ratio.filter(pl.col("raw").is_between(*RATIO_BOUNDS))
    return out, {"un_1990_stock_within_ratio_bounds": round(float(inside["Ud"].sum()) / tot, 3)}


def age_profiles(foreign: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """dest, sex, year, group, prof (sums to 1 over groups), with 2024 copied from 2020 and the
    years before 1990 from 1990."""
    world = (
        foreign.group_by("sex", "year", "group").agg(pl.col("stock").sum())
        .with_columns((pl.col("stock") / pl.col("stock").sum().over("sex", "year")).alias("w"))
        .drop("stock")
    )  # fmt: skip
    prof = foreign.with_columns(
        (pl.col("stock") / pl.col("stock").sum().over("dest", "sex", "year")).alias("prof")
    ).drop("stock")

    def copy(df: pl.DataFrame, src: int, years: list[int]) -> list[pl.DataFrame]:
        base = df.filter(pl.col("year") == src)
        return [base.with_columns(pl.lit(y).cast(df.schema["year"]).alias("year")) for y in years]

    prof = pl.concat([prof, *copy(prof, 2020, [2024]), *copy(prof, 1990, EARLY_YEARS)])
    world = pl.concat([world, *copy(world, 2020, [2024]), *copy(world, 1990, EARLY_YEARS)])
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


def flow_shares(years: list[int], stock: np.ndarray) -> np.ndarray:
    """Destination shares of the moves around each stock year: stock[k, j] is the number born
    in one origin living in destination j in years[k]. Moves to j over an interval are the
    growth of its stock beyond what survival leaves, ``max(0, S2 - SURVIVAL^(dt/10) S1)``, plus
    ``TURNOVER`` per decade of the stock (people replacing those who return or die, which keeps
    a shrinking stock among the destinations). The row for years[k] averages the intervals on
    either side."""
    n = len(years)
    intervals = []
    for k in range(n - 1):
        dt = (years[k + 1] - years[k]) / 10
        w = np.maximum(0.0, stock[k + 1] - SURVIVAL**dt * stock[k])
        w = w + TURNOVER * dt * (stock[k] + stock[k + 1]) / 2
        intervals.append(w / w.sum() if w.sum() > 0 else np.zeros_like(w))
    out = np.empty_like(stock)
    for k in range(n):
        near = [intervals[i] for i in (k - 1, k) if 0 <= i < n - 1]
        out[k] = np.mean(near, axis=0)
    return out


def destinations(stock: pl.DataFrame) -> dict[str, dict[str, Any]]:
    """Per origin: destinations (those reaching ``MIN_DEST`` of the stock in any year) and, per
    year, each one's share of the moves around that year (``flow_shares``)."""
    both = stock.group_by("origin", "dest", "year").agg(pl.col("stock").sum())
    out: dict[str, dict[str, Any]] = {}
    for (origin,), g in both.group_by("origin"):
        wide = (
            g.pivot(on="year", index="dest", values="stock").fill_null(0.0)
            .select("dest", *[pl.col(str(y)) if str(y) in g["year"].cast(pl.Utf8).to_list()
                              else pl.lit(0.0).alias(str(y)) for y in YEARS])
        )  # fmt: skip
        m = wide.select([str(y) for y in YEARS]).to_numpy().T  # years × dests
        tot = m.sum(axis=1, keepdims=True)
        held = np.divide(m, tot, out=np.zeros_like(m), where=tot > 0)
        names = wide["dest"].to_list()
        keep = [j for j in range(len(names)) if held[:, j].max() >= MIN_DEST]
        if not keep:
            continue
        shares = flow_shares(YEARS, m[:, keep])
        order = sorted(range(len(keep)), key=lambda j: -held[-1, keep[j]])
        rows = []
        for k in range(len(YEARS)):
            vals = [float(shares[k, j]) for j in order]
            t = sum(vals)
            rows.append([round(v / t, 5) if t > 0 else 0.0 for v in vals])
        out[str(origin)] = {"iso3": [names[keep[j]] for j in order], "share": rows}
    return out


def build() -> list[Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    un = inputs.stock_by_origin()
    early, early_report = early_stock(un, inputs.wb_stock())
    stock = pl.concat([early.select(un.columns).cast(un.schema), un])
    foreign = inputs.foreign_by_age()
    pop = inputs.population_by_age(YEARS)
    sh = shares(stock, foreign, pop)
    dest = destinations(stock)
    table: dict[str, Any] = {}
    report: dict[str, Any] = {"countries": 0, **early_report, "share_abroad_1960": {},
                              "share_abroad_2024": {}}  # fmt: skip
    for (origin,), g in sh.group_by("origin"):
        if origin not in dest:
            continue
        entry: dict[str, Any] = {"years": YEARS, "ageMid": AGE_MID}
        for sex in inputs.SEXES:
            gs = g.filter(pl.col("sex") == sex)
            entry[sex] = [
                [round(float(v), 5) for v in gs.filter(pl.col("year") == y).sort("group")["share"]]
                for y in YEARS
            ]
        entry["dest"] = dest[origin]
        table[str(origin)] = entry
        for year in (1960, 2024):
            gy = g.filter(pl.col("year") == year)
            out_, home_ = float(gy["abroad"].sum()), float(gy["home"].sum())
            report[f"share_abroad_{year}"][str(origin)] = round(out_ / (out_ + home_), 4)
    report["stock_by_year_millions"] = {
        str(y): round(float(stock.filter(pl.col("year") == y)["stock"].sum()) / 1e6, 1)
        for y in YEARS
    }
    report["countries"] = len(table)
    TABLE.write_text(json.dumps(table, separators=(",", ":")))
    top = sorted(report["share_abroad_2024"].items(), key=lambda kv: -kv[1])
    report["highest"] = top[:15]
    (OUT_DIR / "report.json").write_text(json.dumps(report, indent=1))
    print(f"wrote {TABLE} ({len(table)} countries)")
    return [TABLE]
