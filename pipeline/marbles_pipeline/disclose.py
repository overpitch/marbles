"""Disclosure control for tables derived from registered microdata (plan §7.4).

Every table estimated from DHS, MICS or IPUMS respondents passes through here before export.
The rule follows the DHS reporting convention: a published proportion must rest on at least
``min_cell`` unweighted respondents (default 25). Conditional tables are published as
distributions of an outcome within groups (for example wealth quintile within admin-1 × urban).
A group with too few respondents is not published from its own data: it takes the
distribution of its nearest coarser group that passes (admin-1 × urban → admin-1 → country),
and that fallback is recorded on every row. A group with no passing ancestor is suppressed.

Raw counts never leave this stage: outputs carry proportions, the level they were estimated
at, and the unweighted size of that level's group (always ≥ ``min_cell``).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import polars as pl

DEFAULT_MIN_CELL = 25


@dataclass
class TableReport:
    table: str
    min_cell: int
    groups: int
    published_by_level: dict[str, int] = field(default_factory=dict)
    suppressed: int = 0
    min_published_n: int | None = None


def _level_name(keys: list[str]) -> str:
    return ",".join(keys) if keys else "(all)"


def disclose_conditional(
    df: pl.DataFrame,
    *,
    table: str,
    levels: list[list[str]],
    outcome: str,
    n_col: str = "n",
    w_col: str = "w",
    w2_col: str | None = None,
    min_cell: int = DEFAULT_MIN_CELL,
) -> tuple[pl.DataFrame, TableReport]:
    """Publish P(outcome | group) with fallback to coarser groups.

    ``df`` has one row per finest group × outcome value, with the unweighted count ``n_col`` and
    the weighted count ``w_col``. ``levels`` lists the grouping keys from finest to coarsest;
    each must be a subset of the one before (``[]`` means the whole table).

    Returns rows ``levels[0] + [outcome, "p", "level", "n_basis"]`` and a report. With
    ``w2_col`` (the sum of squared weights), rows also carry ``ess``: Kish's effective sample
    size of the group the distribution was estimated from, ``(Σw)² / Σw²``.
    """
    if not levels:
        raise ValueError("levels must name at least the finest grouping")
    finest = levels[0]
    for a, b in zip(levels, levels[1:], strict=False):
        if not set(b) <= set(a):
            raise ValueError(f"level {b} is not coarser than {a}")
    missing = {*finest, outcome, n_col, w_col, *([w2_col] if w2_col else [])} - set(df.columns)
    if missing:
        raise ValueError(f"{table}: missing columns {sorted(missing)}")
    if df.is_empty():
        return pl.DataFrame(), TableReport(table, min_cell, 0)

    groups = df.select(finest).unique()
    groups = groups.with_columns(pl.lit(None, dtype=pl.Int32).alias("level"))
    dists: list[pl.DataFrame] = []
    extra = ["ess"] if w2_col else []

    for i, keys in enumerate(levels):
        by: list[str | pl.Expr] = [*keys] if keys else [pl.lit(1).alias("_all")]
        key_cols = keys or ["_all"]
        sums = [pl.col(n_col).sum(), pl.col(w_col).sum()]
        if w2_col:
            sums.append(pl.col(w2_col).sum())
        agg = df.group_by([*by, outcome]).agg(sums)
        tot = [pl.col(n_col).sum().alias("n_basis"), pl.col(w_col).sum().alias("_wt")]
        if w2_col:
            tot.append((pl.col(w_col).sum() ** 2 / pl.col(w2_col).sum()).alias("ess"))
        totals = agg.group_by(key_cols).agg(tot)
        dist = (
            agg.drop(*([w2_col] if w2_col else []))
            .join(totals, on=key_cols)
            .filter(pl.col("n_basis") >= min_cell)
            .with_columns((pl.col(w_col) / pl.col("_wt")).alias("p"))
            .select([*key_cols, outcome, "p", "n_basis", *extra])
            .with_columns(pl.lit(i, dtype=pl.Int32).alias("level"))
        )
        passing = totals.filter(pl.col("n_basis") >= min_cell).select(key_cols)
        # Assign this level to groups still unassigned whose ancestor passes.
        g = groups if keys else groups.with_columns(pl.lit(1).alias("_all"))
        hit = g.join(passing, on=key_cols, how="semi").filter(pl.col("level").is_null())
        if not hit.is_empty():
            hit = hit.with_columns(pl.lit(i, dtype=pl.Int32).alias("level"))
            joined = hit.select([*finest, *([] if keys else ["_all"])]).join(dist, on=key_cols)
            dists.append(joined.select([*finest, outcome, "p", "level", "n_basis", *extra]))
            groups = groups.update(hit.select([*finest, "level"]), on=finest, how="left")

    out = (
        pl.concat(dists).sort([*finest, outcome])
        if dists
        else pl.DataFrame(
            schema={
                **{k: df.schema[k] for k in finest},
                outcome: df.schema[outcome],
                "p": pl.Float64,
                "level": pl.Int32,
                "n_basis": df.schema[n_col],
                **({"ess": pl.Float64} if w2_col else {}),
            }
        )
    )
    report = TableReport(table=table, min_cell=min_cell, groups=groups.height)
    for i, keys in enumerate(levels):
        k = groups.filter(pl.col("level") == i).height
        if k:
            report.published_by_level[_level_name(keys)] = k
    report.suppressed = groups.filter(pl.col("level").is_null()).height
    if out.height:
        report.min_published_n = int(out["n_basis"].min())  # type: ignore[arg-type]
    assert_disclosed(out, min_cell)
    return out, report


def assert_disclosed(table: pl.DataFrame, min_cell: int = DEFAULT_MIN_CELL) -> None:
    """Export gate: refuse any table carrying counts or resting on too few respondents."""
    if table.is_empty():
        return
    if "n_basis" not in table.columns:
        raise ValueError("table has no n_basis column; it did not pass the disclosure stage")
    forbidden = {"n", "w", "count", "caseid", "serial", "pernum"} & set(table.columns)
    if forbidden:
        raise ValueError(f"table carries respondent-level or count columns: {sorted(forbidden)}")
    raw = table["n_basis"].min()
    smallest = None if raw is None else int(raw)  # type: ignore[arg-type]
    if smallest is not None and smallest < min_cell:
        raise ValueError(f"a published group rests on {smallest} < {min_cell} respondents")


def write_report(reports: list[TableReport], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([asdict(r) for r in reports], indent=2) + "\n")
