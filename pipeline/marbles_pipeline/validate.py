"""`marbles-pipeline validate`: the calibration report (plan §8).

Reads the tallies `tools/calibrate.ts` wrote to ``<build>/validation/sim.json`` (large simulated
birth cohorts, tables as published) and compares them with:

- **births by country** (WPP), which the draw should reproduce;
- **survival on the cohort diagonal** by country and sex (the engine's life-table target): the
  wealth gradients must leave each cohort's survival as published;
- **under-5 deaths by household wealth fifth** (DHS STATcompiler, the survey nearest the
  cohort): the gradient was fitted to these surveys pooled over time, so this shows how one
  cohort compares with one survey;
- **under-5 deaths in towns and in the countryside** (DHS STATcompiler, the survey nearest the
  cohort): not fitted outside the survey hands' under-5 model, where the gap follows only from
  households in towns being richer;
- **where the cohort lives in the reference year** (WPP population by 5-year age group), which
  tests births, survival and moves together, none of them fitted to it;
- **foreign-born shares in 2020** by destination and age (UN migrant stock by age), which the
  moves were fitted to by origin, not by destination;
- **schooling by level** (WIC2023 cohort shares, the engine's target);
- **schooling by household wealth fifth** (DHS STATcompiler, women's and men's attainment by
  wealth quintile, the survey nearest the cohort at about 30): how the people with no schooling,
  and those who finished secondary school, spread over the fifths of households by wealth; not
  fitted to it;
- **children ever born** of women who reached 50 (WPP cohort fertility, the engine's target);
- **households of the living on the income scales** in the reference year: within the country
  they live in, a tenth in each tenth of ranks (PIP describes the living); on the world scale,
  the tenths the PIP/WID scale implies for the countries and ages the cohort stands for (WPP
  population by age), so differential mortality, adult incomes and moves are all tested.

Writes ``<build>/validation/report.json`` and ``report.md``.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import polars as pl

from .paths import BUILD_DIR

TOP = 12
Z = 4.0  # "within sampling error": |difference| under 4 standard errors
MIN_BIRTHS_U5 = 4000
MIN_GROUP = 200  # drawn persons in a schooling group for the wealth check
MIN_SHARE = 0.03  # the group's share of the survey's women (men)
SURVEY_AGE = 30  # survey women and men are 15-49; the cohort is matched near this age
SEXES = {"female": "women", "male": "men"}
#: Schooling groups for the wealth check: engine levels, and the DHS levels (none, some primary,
#: primary, some secondary, secondary, higher) they correspond to.
SCHOOL_GROUPS = {
    "none": (["none"], [0]),
    "secondary": (["upperSecondary", "postSecondary"], [4, 5]),
}
DESTINATIONS = ["USA", "DEU", "SAU", "GBR", "FRA", "RUS", "ARE", "CAN", "AUS", "ESP", "ITA"]


def _share_se(p: float, n: float) -> float:
    return math.sqrt(max(p * (1 - p), 1e-12) / max(n, 1))


def _status(diff: float, se: float) -> str:
    return "within sampling error" if abs(diff) <= Z * se else "differs"


def check_births(cohorts: dict[str, Any], wpp: pl.DataFrame, n: int) -> list[dict[str, Any]]:
    rows = []
    for y, c in cohorts.items():
        year = int(y)
        target = wpp.filter(pl.col("year") == year)
        total = float(target["births"].sum())
        top = target.sort("births", descending=True).head(TOP)
        for iso3, b in top.select("iso3", "births").iter_rows():
            p, sim = b / total, c["births"].get(iso3, 0) / n
            se = _share_se(p, n)
            rows.append(
                {"cohort": year, "iso3": iso3, "wpp": p, "sim": sim, "status": _status(sim - p, se)}
            )
    return rows


def check_survival(cohorts: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for y, c in cohorts.items():
        top = sorted(c["births"], key=lambda k: -c["births"][k])[:TOP]
        for iso3 in top:
            for sex in ("female", "male"):
                born = c["bySex"].get(f"{iso3}:{sex}", 0)
                for key, target in c["survivalTarget"].items():
                    ci, cs, age = key.split(":")
                    if ci != iso3 or cs != sex:
                        continue
                    sim = c["alive"].get(key, 0) / born if born else 0.0
                    rows.append(
                        {
                            "cohort": int(y),
                            "iso3": iso3,
                            "sex": sex,
                            "age": int(age),
                            "target": target,
                            "sim": sim,
                            "n": born,
                            "status": _status(sim - target, _share_se(target, born)),
                        }
                    )
    return rows


def check_u5_wealth(cohorts: dict[str, Any], dhs: pl.DataFrame) -> list[dict[str, Any]]:
    """U5MR by wealth fifth: simulated cohort vs the DHS survey whose 10-year window is nearest
    the cohort (births in the 10 years before the survey)."""
    u5 = _u5(dhs, "quintile")
    rows = []
    for y, c in cohorts.items():
        year = int(y)
        for iso3, births in c["births"].items():
            if births < MIN_BIRTHS_U5 or f"{iso3}:1:births" not in c["u5"]:
                continue
            cand = u5.filter(
                (pl.col("iso3") == iso3) & pl.col("year").is_between(year + 1, year + 10)
            )
            if cand.is_empty():
                continue
            best = cand.with_columns((pl.col("year") - year - 5).abs().alias("d")).sort("d")
            sid = best["survey_id"][0]
            pub = {
                q: r
                for q, r in cand.filter(pl.col("survey_id") == sid)
                .select("quintile", "u5")
                .iter_rows()
            }
            sim = {}
            for q in range(1, 6):
                b = c["u5"].get(f"{iso3}:{q}:births", 0)
                sim[q] = 1000 * c["u5"].get(f"{iso3}:{q}:deaths", 0) / b if b else float("nan")
            if len(pub) < 5:
                continue
            rows.append(
                {
                    "cohort": year,
                    "iso3": iso3,
                    "survey": sid,
                    "dhs": [round(pub[q], 1) for q in range(1, 6)],
                    "sim": [round(sim[q], 1) for q in range(1, 6)],
                    "dhs_ratio": pub[1] / pub[5] if pub[5] else None,
                    "sim_ratio": sim[1] / sim[5] if sim[5] else None,
                }
            )
    return rows


def _u5(dhs: pl.DataFrame, key: str) -> pl.DataFrame:
    """Deaths before 5 per 1,000 from a survey's infant and child rates."""
    return (
        dhs.pivot(on="band", index=["survey_id", "iso3", "year", key], values="rate")
        .drop_nulls()
        .with_columns(
            (1000 * (1 - (1 - pl.col("infant") / 1000) * (1 - pl.col("child") / 1000))).alias("u5")
        )
    )


def check_u5_urban(cohorts: dict[str, Any], dhs: pl.DataFrame) -> list[dict[str, Any]]:
    """U5MR in towns and in the countryside: simulated cohort (drawn persons with a birth hand,
    which says urban or rural) vs the DHS survey whose 10-year window is nearest the cohort."""
    u5 = _u5(dhs, "urban")
    rows = []
    for y, c in cohorts.items():
        year = int(y)
        tally = c.get("u5Urban", {})
        for iso3, births in c["births"].items():
            if births < MIN_BIRTHS_U5:
                continue
            n = {u: tally.get(f"{iso3}:{u}:births", 0) for u in (0, 1)}
            if min(n.values()) < MIN_BIRTHS_U5 / 10:
                continue
            cand = u5.filter(
                (pl.col("iso3") == iso3) & pl.col("year").is_between(year + 1, year + 10)
            )
            if cand.is_empty():
                continue
            best = cand.with_columns((pl.col("year") - year - 5).abs().alias("d")).sort("d")
            sid = best["survey_id"][0]
            pub = dict(cand.filter(pl.col("survey_id") == sid).select("urban", "u5").iter_rows())
            if len(pub) < 2:
                continue
            sim = {u: 1000 * tally.get(f"{iso3}:{u}:deaths", 0) / n[u] for u in (0, 1)}
            rows.append(
                {
                    "cohort": year,
                    "iso3": iso3,
                    "survey": sid,
                    "dhs": [round(pub[0], 1), round(pub[1], 1)],
                    "sim": [round(sim[0], 1), round(sim[1], 1)],
                    "births": [n[0], n[1]],
                    "dhs_ratio": pub[0] / pub[1] if pub[1] else None,
                    "sim_ratio": sim[0] / sim[1] if sim[1] else None,
                }
            )
    return rows


def check_residence(sim: dict[str, Any], pop: pl.DataFrame) -> list[dict[str, Any]]:
    ref = sim["referenceYear"]
    rows = []
    for y, c in sim["cohorts"].items():
        age = ref - int(y)
        g = min(age // 5, 15)
        target = pop.filter((pl.col("year") == ref) & (pl.col("group") == g))
        tot = target.group_by("iso3").agg(pl.col("pop").sum())
        world = float(tot["pop"].sum())
        alive = sum(c["residence"].values())
        for iso3, p in tot.sort("pop", descending=True).head(TOP).iter_rows():
            share, s = p / world, c["residence"].get(iso3, 0) / alive if alive else 0.0
            rows.append(
                {
                    "cohort": int(y),
                    "age": age,
                    "iso3": iso3,
                    "wpp": share,
                    "sim": s,
                    "relative": s / share - 1 if share else None,
                    "status": _status(s - share, _share_se(share, alive)),
                }
            )
    return rows


def check_foreign(
    sim: dict[str, Any], foreign: pl.DataFrame, pop: pl.DataFrame
) -> list[dict[str, Any]]:
    year = sim["migrationYear"]
    f = foreign.filter(pl.col("year") == year).group_by("dest", "group").agg(pl.col("stock").sum())
    p = pop.filter(pl.col("year") == year).group_by("iso3", "group").agg(pl.col("pop").sum())
    rows = []
    for y, c in sim["cohorts"].items():
        age = year - int(y)
        if age < 15:
            continue
        g = min(age // 5, 15)
        for d in DESTINATIONS:
            total = c["migration"].get(f"{d}:total", 0)
            if total < 200:
                continue
            fs = f.filter((pl.col("dest") == d) & (pl.col("group") == g))["stock"]
            ps = p.filter((pl.col("iso3") == d) & (pl.col("group") == g))["pop"]
            if fs.is_empty() or ps.is_empty() or ps[0] == 0:
                continue
            target = float(fs[0]) / float(ps[0])
            s = c["migration"].get(f"{d}:foreign", 0) / total
            rows.append(
                {
                    "cohort": int(y),
                    "age": age,
                    "dest": d,
                    "ims": target,
                    "sim": s,
                    "n": total,
                    "status": _status(s - target, _share_se(target, total)),
                }
            )
    return rows


def check_schooling(cohorts: dict[str, Any], levels: list[str]) -> list[dict[str, Any]]:
    rows = []
    for y, c in cohorts.items():
        top = sorted(c["births"], key=lambda k: -c["births"][k])[:TOP]
        for iso3 in top:
            for sex in ("female", "male"):
                counts = [c["school"].get(f"{iso3}:{sex}:{lv}", 0) for lv in levels]
                n = sum(counts)
                if n < 500:
                    continue
                target = c["schoolingTarget"][f"{iso3}:{sex}"]
                diffs = [k / n - t for k, t in zip(counts, target, strict=True)]
                worst = max(range(len(levels)), key=lambda i: abs(diffs[i]))
                se = _share_se(target[worst], n)
                rows.append(
                    {
                        "cohort": int(y),
                        "iso3": iso3,
                        "sex": sex,
                        "n": n,
                        "level": levels[worst],
                        "target": target[worst],
                        "sim": counts[worst] / n,
                        "status": _status(diffs[worst], se),
                    }
                )
    return rows


def check_school_wealth(
    cohorts: dict[str, Any], dhs: dict[str, pl.DataFrame]
) -> list[dict[str, Any]]:
    """Schooling by the household's wealth fifth: for drawn persons who reached 25 and live in
    their birth country (fifth of their household's rank as an adult), and for the DHS survey
    nearest the cohort at about SURVEY_AGE (women and men 15-49, wealth quintile of the household
    they live in), the share of each schooling group in each fifth. The quintiles hold about a
    fifth of the survey's people each, so a group's spread over them is the survey's shares
    normalised."""
    rows = []
    for y, c in cohorts.items():
        year = int(y)
        tally = c.get("schoolByFifth", {})
        for (iso3, sex), counts in _by_country_sex(tally).items():
            surveys = dhs[SEXES[sex]].filter(
                (pl.col("iso3") == iso3)
                & pl.col("year").is_between(year + SURVEY_AGE - 10, year + SURVEY_AGE + 10)
            )
            if surveys.is_empty():
                continue
            gap = (pl.col("year") - year - SURVEY_AGE).abs().alias("d")
            best = surveys.with_columns(gap).sort("d", "year")
            shares = best["shares"][0].to_list()
            for group, (levels, cols) in SCHOOL_GROUPS.items():
                sim = [sum(counts.get((q, lv), 0) for lv in levels) for q in range(1, 6)]
                pub = [sum(shares[q][k] for k in cols) for q in range(5)]
                n = sum(sim)
                if n < MIN_GROUP or sum(pub) / 5 < MIN_SHARE:
                    continue
                sim_s = [x / n for x in sim]
                pub_s = [x / sum(pub) for x in pub]
                # The fifth the group leans to: poorest for no schooling, richest for secondary.
                k = 0 if group == "none" else 4
                diff = sim_s[k] - pub_s[k]
                rows.append(
                    {
                        "cohort": year,
                        "iso3": iso3,
                        "sex": sex,
                        "group": group,
                        "survey": best["survey_id"][0],
                        "n": n,
                        "dhs": [round(x, 3) for x in pub_s],
                        "sim": [round(x, 3) for x in sim_s],
                        "status": _status(diff, _share_se(pub_s[k], n)),
                    }
                )
    return rows


def _by_country_sex(tally: dict[str, int]) -> dict[tuple[str, str], dict[tuple[int, str], int]]:
    out: dict[tuple[str, str], dict[tuple[int, str], int]] = {}
    for key, v in tally.items():
        iso3, sex, q, level = key.split(":")
        out.setdefault((iso3, sex), {})[(int(q), level)] = v
    return out


def check_children(cohorts: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for y, c in cohorts.items():
        top = sorted(c["births"], key=lambda k: -c["births"][k])[:TOP]
        for iso3 in top:
            women = c["kids"].get(f"{iso3}:women", 0)
            if women < 500:
                continue
            mean = c["kids"].get(f"{iso3}:children", 0) / women
            target = c["fertilityTarget"][iso3]
            # The SD of the number of children is about the square root of the mean or more.
            se = math.sqrt(max(target, 1.0) * 1.5 / women)
            rows.append(
                {
                    "cohort": int(y),
                    "iso3": iso3,
                    "women": women,
                    "target": target,
                    "sim": mean,
                    "none": c["kids"].get(f"{iso3}:none", 0) / women,
                    "status": _status(mean - target, se),
                }
            )
    return rows


TENTHS = 10
SCALE_POINTS = 2000
#: Cohorts younger than this are shown without a target: their household is the one they were
#: born into, and children live in poorer households more often than adults do.
ADULT_AGE = 25
NO_TARGET = "no target (under 25)"


def _scale_tenths(build: str, iso3: str, year: int) -> list[float] | None:
    """Shares of a country's households in each tenth of the world scale in ``year``, with
    within-country ranks uniform (the scale's own premise), as the engine interpolates it."""
    path = BUILD_DIR / build / "country" / f"{iso3}.json"
    if not path.exists():
        return None
    shard = json.loads(path.read_text())
    w = shard["wealth"]
    yi = year - shard["startYear"]
    if not 0 <= yi < len(w["gp"]):
        return None
    ranks, row = w["ranks"], w["gp"][yi]
    counts = [0] * TENTHS
    i = 0
    for k in range(SCALE_POINTS):
        r = (k + 0.5) / SCALE_POINTS
        while i < len(ranks) - 2 and r > ranks[i + 1]:
            i += 1
        r0, r1 = ranks[i], ranks[i + 1]
        f = (r - r0) / (r1 - r0) if r1 > r0 else 0.0
        gp = min(100.0, max(0.0, row[i] + f * (row[i + 1] - row[i])))
        counts[min(TENTHS - 1, int(gp // 10))] += 1
    return [c / SCALE_POINTS for c in counts]


def _worst(sim: list[float], target: list[float], n: float) -> dict[str, Any]:
    k = max(range(TENTHS), key=lambda i: abs(sim[i] - target[i]))
    return {
        "worst_tenth": k + 1,
        "status": _status(sim[k] - target[k], _share_se(target[k], n)),
    }


def check_living_wealth(sim: dict[str, Any], pop: pl.DataFrame, build: str) -> list[dict[str, Any]]:
    """Households of the cohort's living in the reference year: by tenth of rank within the
    country they live in (target: a tenth each), and by tenth of the world scale (target: the
    scale's tenths for the WPP population of the cohort's 5-year age group, by country). Both
    targets hold for adults; younger cohorts are shown without one. The last rows pool the adult
    cohorts, each weighted by its age group's population."""
    ref = sim["referenceYear"]
    scales: dict[str, list[float] | None] = {}
    rows: list[dict[str, Any]] = []
    pooled_w: list[tuple[float, list[float], list[float], list[float]]] = []
    for y, c in sim["cohorts"].items():
        age = ref - int(y)
        if "worldLiving" not in c or age < 1:
            continue
        g = min(age // 5, 15)
        grp = pop.filter((pl.col("year") == ref) & (pl.col("group") == g))
        target = [0.0] * TENTHS
        total = 0.0
        for iso3, p in grp.group_by("iso3").agg(pl.col("pop").sum()).iter_rows():
            if iso3 not in scales:
                scales[iso3] = _scale_tenths(build, iso3, ref)
            sc = scales[iso3]
            if sc is None or p <= 0:
                continue
            total += p
            target = [t + p * v for t, v in zip(target, sc, strict=True)]
        if total <= 0:
            continue
        target = [t / total for t in target]
        n = sum(c["worldLiving"].values())
        world = [c["worldLiving"].get(str(k + 1), 0) / n for k in range(TENTHS)]
        rank_counts = [0] * TENTHS
        for key, v in c["rankLiving"].items():
            rank_counts[int(key.rsplit(":", 1)[1]) - 1] += v
        rank = [k / max(sum(rank_counts), 1) for k in rank_counts]
        even = [1 / TENTHS] * TENTHS
        cohort_rows = [
            {"cohort": int(y), "age": age, "n": n, "scale": "world", "target": target,
             "sim": world, **_worst(world, target, n)},
            {"cohort": int(y), "age": age, "n": n, "scale": "country", "target": even,
             "sim": rank, **_worst(rank, even, n)},
        ]  # fmt: skip
        if age < ADULT_AGE:
            for r in cohort_rows:
                r["status"] = NO_TARGET
        else:
            pooled_w.append((total, target, world, rank))
        rows.extend(cohort_rows)
    if pooled_w:
        wsum = sum(w for w, *_ in pooled_w)

        def mix(i: int) -> list[float]:
            return [sum(w * v[i - 1][k] for w, *v in pooled_w) / wsum for k in range(TENTHS)]

        n = sum(r["n"] for r in rows if r["scale"] == "world" and r["status"] != NO_TARGET)
        target, world, rank = mix(1), mix(2), mix(3)
        even = [1 / TENTHS] * TENTHS
        rows.append({"cohort": None, "age": None, "n": n, "scale": "world", "target": target,
                     "sim": world, **_worst(world, target, n)})  # fmt: skip
        rows.append({"cohort": None, "age": None, "n": n, "scale": "country", "target": even,
                     "sim": rank, **_worst(rank, even, n)})  # fmt: skip
    return rows


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def _summary(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "no rows"
    scored = [r for r in rows if r.get("status") != NO_TARGET]
    ok = sum(1 for r in scored if r.get("status") == "within sampling error")
    return f"{ok} of {len(scored)} within sampling error"


def markdown(report: dict[str, Any]) -> str:
    out = [
        f"# Calibration report: data build {report['build']}",
        "",
        f"Simulated birth cohorts of {report['n']:,} drawn persons each, with the tables as "
        f'published (no uncertainty shocks). "Within sampling error": the difference is under '
        f"{Z:.0f} standard errors of the simulation.",
        "",
    ]
    b = report["births"]
    out += [
        "## Births by country (WPP)",
        "",
        _summary(b),
        "",
        "| Cohort | Country | WPP | Simulated | |",
        "| --- | --- | --- | --- | --- |",
    ]
    out += [
        f"| {r['cohort']} | {r['iso3']} | {_pct(r['wpp'])} | {_pct(r['sim'])} | {r['status']} |"
        for r in b
        if r["cohort"] in (1965, 1995)
    ]
    s = report["survival"]
    out += [
        "",
        "## Survival on the cohort diagonal (life tables)",
        "",
        _summary(s),
        "",
        "Differences that remain come from moves abroad: a drawn person who moves dies at the "
        "rates of the country they live in.",
        "",
        "| Cohort | Country | Sex | Age | Life tables | Simulated | |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    out += [
        f"| {r['cohort']} | {r['iso3']} | {r['sex']} | {r['age']} | {_pct(r['target'])} | "
        f"{_pct(r['sim'])} | {r['status']} |"
        for r in s
        if r["status"] != "within sampling error"
    ][:30]
    u = report["u5_wealth"]
    out += [
        "",
        "## Under-5 deaths by household wealth fifth (DHS)",
        "",
        "Deaths before 5 per 1,000 births, poorest to richest fifth. DHS rates are for births "
        "in the 10 years before the survey; the simulated rates are for one birth cohort.",
        "",
        "| Cohort | Country | Survey | DHS | Simulated | Ratio poorest/richest, DHS | Simulated |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in u:
        dr = f"{r['dhs_ratio']:.2f}" if r["dhs_ratio"] else "–"
        sr = f"{r['sim_ratio']:.2f}" if r["sim_ratio"] else "–"
        out.append(
            f"| {r['cohort']} | {r['iso3']} | {r['survey']} | "
            f"{' / '.join(f'{v:.0f}' for v in r['dhs'])} | "
            f"{' / '.join(f'{v:.0f}' for v in r['sim'])} | {dr} | {sr} |"
        )
    uu = report.get("u5_urban", [])
    out += [
        "",
        "## Under-5 deaths in the countryside and in towns (DHS)",
        "",
        "Deaths before 5 per 1,000 births, rural then urban, for drawn persons whose birth hand "
        "says where they were born. DHS rates are for births in the 10 years before the survey.",
        "",
        "| Cohort | Country | Survey | DHS | Simulated | Ratio rural/urban, DHS | Simulated |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in uu:
        dr = f"{r['dhs_ratio']:.2f}" if r["dhs_ratio"] else "–"
        sr = f"{r['sim_ratio']:.2f}" if r["sim_ratio"] else "–"
        out.append(
            f"| {r['cohort']} | {r['iso3']} | {r['survey']} | "
            f"{' / '.join(f'{v:.0f}' for v in r['dhs'])} | "
            f"{' / '.join(f'{v:.0f}' for v in r['sim'])} | {dr} | {sr} |"
        )
    rs = report["residence"]
    out += [
        "",
        "## Where the cohort lives in the reference year (WPP population by age)",
        "",
        _summary(rs),
        "",
        "WPP's figure is the 5-year age group that contains the cohort.",
        "",
        "| Cohort | Age | Country | WPP | Simulated | Relative | |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    out += [
        f"| {r['cohort']} | {r['age']} | {r['iso3']} | {_pct(r['wpp'])} | {_pct(r['sim'])} | "
        f"{100 * (r['relative'] or 0):+.0f}% | {r['status']} |"
        for r in rs
    ]
    fo = report["foreign"]
    out += [
        "",
        "## Foreign-born shares in 2020 (UN migrant stock by age)",
        "",
        _summary(fo),
        "",
        "| Cohort | Age | Destination | UN | Simulated | |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    out += [
        f"| {r['cohort']} | {r['age']} | {r['dest']} | {_pct(r['ims'])} | {_pct(r['sim'])} | "
        f"{r['status']} |"
        for r in fo
    ]
    sc = report["schooling"]
    out += [
        "",
        "## Schooling by level (WIC2023)",
        "",
        _summary(sc),
        "",
        "The level with the largest difference, per country, sex and cohort, among those "
        "shown as differing.",
        "",
        "| Cohort | Country | Sex | Level | WIC2023 | Simulated |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    out += [
        f"| {r['cohort']} | {r['iso3']} | {r['sex']} | {r['level']} | {_pct(r['target'])} | "
        f"{_pct(r['sim'])} |"
        for r in sc
        if r["status"] != "within sampling error"
    ]
    sw = report.get("school_wealth", [])
    out += [
        "",
        "## Schooling by household wealth fifth (DHS)",
        "",
        _summary(sw),
        "",
        "Of the people with no schooling, the share in each fifth of households by wealth, "
        "poorest first; of those who finished secondary school, the same. Simulated: drawn "
        "persons who reached 25 and live in their birth country, by their household as an "
        "adult. DHS: women or men aged 15 to 49 by their household's wealth quintile, in the "
        "survey nearest the year the cohort was 30. DHS ranks households by what they own; "
        "Marbles by income or consumption.",
        "",
        "| Cohort | Country | Sex | Group | Survey | DHS | Simulated | |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    out += [
        f"| {r['cohort']} | {r['iso3']} | {r['sex']} | {r['group']} | {r['survey']} | "
        f"{' / '.join(f'{100 * v:.0f}' for v in r['dhs'])} | "
        f"{' / '.join(f'{100 * v:.0f}' for v in r['sim'])} | {r['status']} |"
        for r in sw
    ]
    ch = report["children"]
    out += [
        "",
        "## Children ever born, women who reached 50 (WPP)",
        "",
        _summary(ch),
        "",
        "| Cohort | Country | WPP | Simulated | Simulated with none | |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    out += [
        f"| {r['cohort']} | {r['iso3']} | {r['target']:.2f} | {r['sim']:.2f} | "
        f"{_pct(r['none'])} | {r['status']} |"
        for r in ch
    ]
    lw = report.get("living_wealth", [])
    out += [
        "",
        "## Households of the living on the income scales (PIP/WID)",
        "",
        _summary(lw),
        "",
        "People alive in the reference year, by tenth of their household's place: on the world "
        "scale (target: the tenths the PIP/WID scale gives the WPP population of the cohort's "
        "age group, country by country) and among households in the country they live in "
        "(target: a tenth in each). The targets are for adults: a cohort under 25 is shown "
        "with its household at birth, and children live in poorer households more often than "
        "adults. The last rows pool the cohorts of 25 and over, weighted by their age groups' "
        "populations. Shares are poorest tenth / middle two / richest tenth.",
        "",
        "| Cohort | Age | Scale | Target | Simulated | Largest gap | |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]

    def ends(v: list[float]) -> str:
        return f"{_pct(v[0])} / {_pct(v[4])}, {_pct(v[5])} / {_pct(v[-1])}"

    for r in lw:
        k = r["worst_tenth"]
        gap = 100 * (r["sim"][k - 1] - r["target"][k - 1])
        out.append(
            f"| {r['cohort'] or 'all 25+'} | {r['age'] if r['age'] is not None else '–'} | "
            f"{r['scale']} | {ends(r['target'])} | {ends(r['sim'])} | tenth {k}: {gap:+.1f} "
            f"points | {r['status']} |"
        )
    return "\n".join(out) + "\n"


def run(build: str) -> list[Path]:
    from .build import load_indicators
    from .family.inputs import schooling_by_wealth
    from .migration.inputs import foreign_by_age, population_by_age
    from .mortality.statcompiler import rates_by_residence, rates_by_wealth

    vdir = BUILD_DIR / build / "validation"
    sim = json.loads((vdir / "sim.json").read_text())
    cohorts = sim["cohorts"]
    years = [int(y) for y in cohorts]
    wpp = load_indicators(min(years), max(years))
    pop = population_by_age([sim["referenceYear"], sim["migrationYear"]])
    report = {
        "build": sim["build"],
        "n": sim["n"],
        "births": check_births(cohorts, wpp, sim["n"]),
        "survival": check_survival(cohorts),
        "u5_wealth": check_u5_wealth(cohorts, rates_by_wealth(verbose=False)),
        "u5_urban": check_u5_urban(cohorts, rates_by_residence(verbose=False)),
        "residence": check_residence(sim, pop),
        "foreign": check_foreign(sim, foreign_by_age(), pop),
        "schooling": check_schooling(cohorts, sim["levels"]),
        "school_wealth": check_school_wealth(
            cohorts, {s: schooling_by_wealth(s, verbose=False) for s in ("women", "men")}
        ),
        "children": check_children(cohorts),
        "living_wealth": check_living_wealth(sim, pop, build),
    }
    (vdir / "report.json").write_text(json.dumps(report, indent=1))
    (vdir / "report.md").write_text(markdown(report))
    return [vdir / "report.json", vdir / "report.md"]
