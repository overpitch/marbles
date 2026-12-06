"""Birth-hand estimation on synthetic harmonized data (no real microdata)."""

import polars as pl
import pytest

from marbles_pipeline.disclose import disclose_conditional
from marbles_pipeline.geo.mics_regions import Place
from marbles_pipeline.hands.run import DEFF, WINDOW, estimate_survey

PLACES = [Place("NORTH", "North", "the North"), Place("CAPITAL", "Capital", "the Capital", "X")]


def _births() -> pl.DataFrame:
    rows = []
    # North: 60 rural births, poorer; Capital: 40 urban births, richer. Plus 30 births too old.
    for i in range(60):
        rows.append(("NORTH", False, 1 + i % 5, "none" if i % 3 else "primary", 2015))
    for i in range(40):
        rows.append(("CAPITAL", True, 6 + i % 5, "higher" if i % 2 else "secondary", 2016))
    for _ in range(30):
        rows.append(("CAPITAL", True, 10, "higher", 2020 - WINDOW - 1))
    return pl.DataFrame(
        {
            "survey_id": "XX2020MICS6",
            "iso3": "XXX",
            "source": "mics",
            "interview_year": 2020,
            "region_label": [r[0] for r in rows],
            "urban": [r[1] for r in rows],
            "wealth_decile": [r[2] for r in rows],
            "mother_edu": [r[3] for r in rows],
            "child_birth_year": [r[4] for r in rows],
            "weight": [1.0] * len(rows),
        }
    )


def _persons() -> pl.DataFrame:
    n = 200
    return pl.DataFrame(
        {
            "age": [5] * n,
            "urban": [i % 2 == 0 for i in range(n)],
            "wealth_quintile": [1 + i % 5 for i in range(n)],
            "mother_edu": ["primary"] * n,
            "father_edu": ["secondary" if i % 4 else "primary" for i in range(n)],
            "weight": [1.0] * n,
        }
    )


def test_hand_tables_are_disclosed_dense_and_windowed() -> None:
    reports: list = []
    s = estimate_survey(_births(), _persons(), reports, PLACES, [None, "X"])
    assert s["fromYear"] == 2020 - WINDOW and s["year"] == 2020
    assert [p["admin1"] for p in s["places"]] == [None, "X"]
    # Place: North rural 60%, Capital urban 40%; the 30 old births are outside the window.
    assert s["place"]["p"] == pytest.approx([0.6, 0.0, 0.0, 0.4])
    assert s["place"]["ess"] == pytest.approx(100 / DEFF)
    # Wealth: shapes [place][urban] over 10 deciles; empty cells borrow a coarser group.
    assert len(s["wealth"]) == 2 and all(len(w) == 2 for w in s["wealth"])
    north_rural = s["wealth"][0][0]["p"]
    assert north_rural == pytest.approx([0.2] * 5 + [0.0] * 5)
    assert s["wealth"][0][1]["p"] == north_rural  # North urban has no births: falls back to North
    for place in s["wealth"]:
        for cell in place:
            assert sum(cell["p"]) == pytest.approx(1.0)
    # Mother: [place][urban][quintile] over 4 levels. Father: [urban][quintile][mother].
    assert len(s["motherEdu"][1][1]) == 5 and len(s["motherEdu"][1][1][0]["p"]) == 4
    assert (
        len(s["fatherEdu"]) == 2 and len(s["fatherEdu"][0]) == 5 and len(s["fatherEdu"][0][0]) == 4
    )
    assert s["fatherEdu"][1][2][1]["p"] == pytest.approx([0, 0.25, 0.75, 0], abs=0.15)
    for r in reports:
        assert r.suppressed == 0
        assert r.min_published_n is None or r.min_published_n >= 25


def test_disclosure_reports_effective_sample_size() -> None:
    df = pl.DataFrame(
        {"g": ["a", "a", "b"], "y": [1, 2, 1], "n": [20, 20, 30], "w": [10.0, 30.0, 30.0],
         "w2": [10.0, 90.0, 60.0]}
    )  # fmt: skip
    out, _ = disclose_conditional(df, table="t", levels=[["g"], []], outcome="y", w2_col="w2")
    a = out.filter(pl.col("g") == "a")
    assert a["ess"][0] == pytest.approx(40.0**2 / 100.0)
    assert set(out.columns) == {"g", "y", "p", "level", "n_basis", "ess"}


def test_mics_citation_names_producer_reference_and_download() -> None:
    from marbles_pipeline.hands.run import mics_citation

    c = mics_citation("VNM2020MICS6")
    assert c["id"] == "mics-VNM2020MICS6"
    assert c["citation"].startswith("General Statistics Office of Viet Nam and UNICEF. Viet Nam")
    assert "Ref. VNM_2020_MICS6" in c["citation"] and "downloaded from" in c["citation"]
    with pytest.raises(ValueError, match="producer"):
        mics_citation("XXX2020MICS6")
