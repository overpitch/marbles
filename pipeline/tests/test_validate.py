from marbles_pipeline import validate


def _cohort() -> dict:
    return {
        "births": {"AAA": 1000, "BBB": 500},
        "bySex": {"AAA:female": 500, "AAA:male": 500},
        "alive": {"AAA:female:5": 450, "AAA:male:5": 300},
        "survivalTarget": {"AAA:female:5": 0.9, "AAA:male:5": 0.9},
        "school": {"AAA:female:none": 300, "AAA:female:primary": 700},
        "schoolingTarget": {
            "AAA:female": [0.3, 0.0, 0.7, 0.0, 0.0, 0.0],
            "AAA:male": [1, 0, 0, 0, 0, 0],
        },
        "kids": {"AAA:women": 600, "AAA:children": 1500, "AAA:none": 60},
        "fertilityTarget": {"AAA": 2.5, "BBB": 3.0},
    }


def test_status_uses_sampling_error() -> None:
    assert validate._status(0.01, 0.01) == "within sampling error"
    assert validate._status(0.05, 0.01) == "differs"


def test_survival_flags_the_odd_sex() -> None:
    rows = validate.check_survival({"1990": _cohort()})
    by_sex = {r["sex"]: r["status"] for r in rows}
    assert by_sex == {"female": "within sampling error", "male": "differs"}


def test_schooling_and_children() -> None:
    levels = ["none", "somePrimary", "primary", "lowerSecondary", "upperSecondary",
              "postSecondary"]  # fmt: skip
    rows = validate.check_schooling({"1990": _cohort()}, levels)
    assert len(rows) == 1 and rows[0]["status"] == "within sampling error"
    kids = validate.check_children({"1960": _cohort()})
    assert kids[0]["sim"] == 2.5 and kids[0]["none"] == 0.1
    assert kids[0]["status"] == "within sampling error"


def test_living_wealth_targets_the_scale(tmp_path, monkeypatch) -> None:
    import json

    import polars as pl

    monkeypatch.setattr(validate, "BUILD_DIR", tmp_path)
    (tmp_path / "b" / "country").mkdir(parents=True)
    # AAA: ranks map straight onto the world scale; BBB: everyone in the bottom tenth.
    for iso3, row in (("AAA", [0.0, 100.0]), ("BBB", [0.0, 5.0])):
        shard = {"startYear": 2026, "wealth": {"ranks": [0.0, 1.0], "gp": [row]}}
        (tmp_path / "b" / "country" / f"{iso3}.json").write_text(json.dumps(shard))
    pop = pl.DataFrame(
        {"iso3": ["AAA", "BBB"], "year": [2026, 2026], "group": [7, 7], "pop": [3.0, 1.0]}
    )
    even = {str(k): 750 for k in range(1, 11)}
    world = {**even, "1": 3250}
    ranks = {f"AAA:{k}": 1000 for k in range(1, 11)}
    sim = {"referenceYear": 2026,
           "cohorts": {"1990": {"worldLiving": world, "rankLiving": ranks}}}  # fmt: skip
    rows = validate.check_living_wealth(sim, pop, "b")
    w = next(r for r in rows if r["scale"] == "world" and r["cohort"] == 1990)
    assert abs(w["target"][0] - (0.75 * 0.1 + 0.25)) < 1e-9
    assert abs(sum(w["target"]) - 1) < 1e-9
    assert w["status"] == "within sampling error"
    c = next(r for r in rows if r["scale"] == "country" and r["cohort"] == 1990)
    assert c["status"] == "within sampling error"
    assert [r["cohort"] for r in rows[-2:]] == [None, None]

    sim["cohorts"]["1990"]["rankLiving"] = {**ranks, "AAA:1": 500}
    c = next(r for r in validate.check_living_wealth(sim, pop, "b") if r["scale"] == "country")
    assert c["status"] == "differs" and c["worst_tenth"] == 1

    # A cohort under 25 is shown without a target, and is left out of the pooled rows.
    young = {"referenceYear": 2026, "cohorts": {"2015": sim["cohorts"]["1990"]}}
    pop2 = pop.with_columns(pl.lit(2).alias("group"))
    rows = validate.check_living_wealth(young, pop2, "b")
    assert {r["status"] for r in rows} == {validate.NO_TARGET}
    assert validate._summary(rows) == "0 of 0 within sampling error"


def test_u5_urban_uses_the_nearest_survey() -> None:
    import polars as pl

    rows = []
    surveys = (("AA2000DHS", 2000, 100.0, 50.0), ("AA1996DHS", 1996, 90.0, 60.0))
    for sid, year, rural, urban in surveys:
        for u, rate in ((0, rural), (1, urban)):
            rows += [
                {"survey_id": sid, "iso3": "AAA", "year": year, "band": "infant", "urban": u,
                 "rate": rate},
                {"survey_id": sid, "iso3": "AAA", "year": year, "band": "child", "urban": u,
                 "rate": 0.0},
            ]  # fmt: skip
    dhs = pl.DataFrame(rows)
    tally = {"AAA:0:births": 3000, "AAA:0:deaths": 270, "AAA:1:births": 1000, "AAA:1:deaths": 60}
    cohort = {"births": {"AAA": 4000, "BBB": 9000}, "u5Urban": tally}
    out = validate.check_u5_urban({"1990": cohort}, dhs)
    assert len(out) == 1
    r = out[0]
    assert r["survey"] == "AA1996DHS"  # births 1986-1995 centre nearest 1990 + 5
    assert r["dhs"] == [90.0, 60.0] and r["sim"] == [90.0, 60.0]
    assert abs(r["sim_ratio"] - 1.5) < 1e-9
    # Too few births in towns: no row.
    cohort["u5Urban"] = {**tally, "AAA:1:births": 100}
    assert validate.check_u5_urban({"1990": cohort}, dhs) == []
