"""Readers run on small synthetic files written here; no real microdata is used or committed."""

import zipfile
from pathlib import Path

import pandas as pd
import polars as pl
import pyreadstat
import pytest

from marbles_pipeline.ingest import dhs, ipums, mics
from marbles_pipeline.ingest.schema import BIRTHS, PERSONS


def cmc(year: int, month: int) -> int:
    return (year - 1900) * 12 + month


def write_dta(path: Path, data: dict[str, list[object]], labels: dict[str, dict[int, str]]) -> None:
    pd.DataFrame(data).to_stata(path, write_index=False, value_labels=labels, version=118)


def dhs_br(year: int, offset: int = 0) -> dict[str, list[object]]:
    return {
        "caseid": ["  1  1  2", "  1  1  2", "  2  4  1"],
        "v001": [1, 1, 2],
        "v005": [1_000_000, 1_000_000, 4_000_000],
        "v008": [cmc(year, 3) - offset] * 3,
        "v011": [cmc(1985, 6) - offset] * 3,
        "v021": [1, 1, 2],
        "v022": [7, 7, 8],
        "v024": [1, 1, 2],
        "v025": [1, 1, 2],
        "v106": [2, 2, 8],
        "v190": [5, 5, 1],
        "v191": [123456, 123456, -98765],
        "v701": [3, 3, 0],
        "b3": [cmc(year - 2, 1) - offset, cmc(year - 6, 12) - offset, cmc(2001, 7) - offset],
        "b4": [1, 2, 2],
        "b5": [1, 0, 1],
        "b7": [None, 14, None],
    }


REGIONS = {"v024": {1: "north central", 2: "south west"}}


def test_dhs_births(tmp_path: Path) -> None:
    write_dta(tmp_path / "NGBR7BFL.DTA", dhs_br(2018), REGIONS)
    df = dhs.read_births(tmp_path, dhs.DhsSurvey("NG2018DHS", "NGA", (2018, 2018)))
    assert df.schema == pl.Schema(BIRTHS)
    assert df["child_birth_year"].to_list() == [2016, 2012, 2001]
    assert df["child_birth_month"].to_list() == [1, 12, 7]
    assert df["child_sex"].cast(pl.String).to_list() == ["male", "female", "female"]
    assert df["alive"].to_list() == [True, False, True]
    assert df["age_at_death_months"].to_list() == [None, 14, None]
    assert df["region_label"].to_list() == ["north central", "north central", "south west"]
    assert df["urban"].to_list() == [True, True, False]
    assert df["mother_edu"].cast(pl.String).to_list() == ["secondary", "secondary", None]
    assert df["partner_edu"].cast(pl.String).to_list() == ["higher", "higher", "none"]
    assert df["mother_id"].to_list() == ["1  1  2", "1  1  2", "2  4  1"]
    assert df["mother_birth_year"].unique().to_list() == [1985]
    assert df["wealth_score"].to_list() == pytest.approx([1.23456, 1.23456, -0.98765])
    assert df["weight"].mean() == pytest.approx(1.0)
    assert df["weight"].to_list() == pytest.approx([0.5, 0.5, 2.0])


def test_dhs_local_calendar_and_zip(tmp_path: Path) -> None:
    # Nepal dates are recorded in Vikram Samvat: 681 months ahead of Gregorian.
    src = tmp_path / "src"
    src.mkdir()
    write_dta(src / "NPBR7HFL.DTA", dhs_br(2022, offset=-681), {})
    survey_dir = tmp_path / "NP2022DHS"
    survey_dir.mkdir()
    with zipfile.ZipFile(survey_dir / "NPBR7HDT.ZIP", "w") as z:
        z.write(src / "NPBR7HFL.DTA", "NPBR7HFL.DTA")
    df = dhs.read_births(survey_dir, dhs.DhsSurvey("NP2022DHS", "NPL", (2022, 2022)))
    assert df["child_birth_year"].to_list() == [2020, 2016, 2001]
    assert df["interview_year"].unique().to_list() == [2022]


def test_dhs_unknown_calendar_is_refused(tmp_path: Path) -> None:
    write_dta(tmp_path / "AFBR71FL.DTA", dhs_br(2015, offset=-7452), {})
    with pytest.raises(ValueError, match="local calendar"):
        dhs.read_births(tmp_path, dhs.DhsSurvey("AF2015DHS", "AFG", (2015, 2016)))


def test_dhs_persons_with_parents(tmp_path: Path) -> None:
    write_dta(
        tmp_path / "NGPR7BFL.DTA",
        {
            "hhid": ["  1 1", "  1 1", "  1 1", "  2 3"],
            "hvidx": [1, 2, 3, 1],
            "hv001": [1, 1, 1, 2],
            "hv005": [2_000_000] * 4,
            "hv008": [cmc(2018, 5)] * 4,
            "hv024": [1, 1, 1, 2],
            "hv025": [2, 2, 2, 1],
            "hv104": [1, 2, 2, 1],
            "hv105": [40, 35, 8, 98],
            "hv106": [3, 1, 1, 0],
            "hv112": [0, 0, 2, 0],
            "hv114": [0, 0, 1, 0],
            "hv270": [3, 3, 3, 4],
        },
        {"hv024": {1: "north", 2: "south"}},
    )
    df = dhs.read_persons(tmp_path, dhs.DhsSurvey("NG2018DHS", "NGA"))
    assert df.schema == pl.Schema(PERSONS)
    child = df.filter(pl.col("person_id") == "1 1:3").row(0, named=True)
    assert child["mother_edu"] == "primary"
    assert child["father_edu"] == "higher"
    assert child["birth_year"] == 2010
    assert df["age"].to_list() == [40, 35, 8, None]
    assert df["mother_edu"].null_count() == 3


def write_sav(path: Path, data: dict[str, list[object]], labels: dict[str, dict[int, str]]) -> None:
    pyreadstat.write_sav(pd.DataFrame(data), str(path), variable_value_labels=labels)


def test_mics6_births(tmp_path: Path) -> None:
    # As UNICEF downloads arrive once a browser has unpacked them: nested, next to the zip.
    nested = tmp_path / "Datasets" / "Country MICS SPSS Datasets"
    nested.mkdir(parents=True)
    (tmp_path / "Datasets" / "Country MICS SPSS Datasets.zip").write_bytes(b"")
    write_sav(
        nested / "wm.sav",
        {
            "HH1": [10, 11],
            "HH2": [1, 1],
            "LN": [2, 2],
            "HH6": [1, 2],
            "HH7": [3, 4],
            "wmweight": [1.5, 0.5],
            "stratum": [1, 2],
            "WDOI": [cmc(2021, 9)] * 2,
            "WDOB": [cmc(1990, 1), cmc(1995, 1)],
            "welevel": [0, 3],
            "windex5": [4, 1],
            "wscore": [0.5, -1.0],
        },
        {
            "welevel": {0: "Pre-primary or none", 1: "Primary", 2: "Lower secondary",
                        3: "Upper secondary", 4: "Higher", 9: "Missing/DK"},
            "HH7": {3: "Lagos", 4: "Kano"},
        },
    )  # fmt: skip
    write_sav(
        nested / "bh.sav",
        {
            "HH1": [10, 10, 11],
            "HH2": [1, 1, 1],
            "LN": [2, 2, 2],
            "BH3": [1, 2, 2],
            "BH4C": [cmc(2015, 2), cmc(2019, 8), cmc(2016, 1)],
            "BH5": [1, 2, 1],
            "BH9C": [None, 3, None],
        },
        {},
    )
    df = mics.read_births(tmp_path, mics.MicsSurvey("NG2021MICS", "NGA", (2021, 2021)))
    assert df.schema == pl.Schema(BIRTHS)
    assert df.height == 3
    rows = df.sort("child_birth_year").to_dicts()
    assert [r["child_birth_year"] for r in rows] == [2015, 2016, 2019]
    assert [r["mother_edu"] for r in rows] == ["none", "secondary", "none"]
    assert [r["region_label"] for r in rows] == ["Lagos", "Kano", "Lagos"]
    assert rows[2]["alive"] is False and rows[2]["age_at_death_months"] == 3


# Every education label seen in real MICS files so far, with the level it must map to.
SEEN_LABELS = {
    # English
    "Pre-primary or none": "none", "Primary": "primary", "Lower secondary": "secondary",
    "Lower secondary (basic)": "secondary", "Upper secondary": "secondary",
    "Upper secondary +": "secondary", "Upper Secondary": "secondary", "Vocational": "secondary",
    "College, university": "higher", "Higher": "higher", "Missing": None, "Missing/DK": None,
    "DK/Missing": None, "Non or ECE": "none", "Post secondary / Non tertiary": "secondary",
    "Basic secondary": "secondary", "Complete secondary": "secondary",
    "Professional primary/middle": "secondary", "Pre-school or none/Primary": "primary",
    "Primary, pre-primary or none": "primary", "Secondary": "secondary",
    "Primary or secondary": "secondary", "Primary vocational": "secondary",
    "Secondary vocational": "secondary", "Vocational High school": "secondary",
    "University/College/Higher": "higher",
    # Household roster (ED5A), all surveys so far
    "ECE": "none", "PRIMARY": "primary", "INTERMEDIATE/LOWER SECONDARY": "secondary",
    "DIPLOMA (5 YEARS AFTER INTERMEDIATE)": "secondary", "SECONDARY/ UPPER SECONDARY": "secondary",
    "DIPLOMA": "higher", "BACHELORS DEGREE": "higher", "HIGHER EDUCATION": "higher",
    "PRE-SCHOOL": "none", "BASIC SECONDARY": "secondary", "COMPLETE SECONDARY": "secondary",
    "PROFESSIONAL PRIMARY/MIDDLE": "secondary", "HIGHER": "higher", "DK": None,
    "NO RESPONSE": None, "LOWER SECONDARY": "secondary", "UPPER SECONDARY": "secondary",
    "POST SECONDARY NON TERTIARY": "secondary", "TERTIARY EDU": "higher",
    "EARLY CHILDHOOD EDUCATION": "none", "GENERAL SECONDARY - GYMNASIUM": "secondary",
    "VOCATIONAL SECONDARY ? 3-YEAR PROGRAM": "secondary", "SECONDARY SCHOOL": "secondary",
    "VOCATIONAL TRAINING CENTERS, TECHNICUM": "secondary",
    "UNIVERSITY, INSTITUTE, COLLEGE": "higher", "ECE / KINDERGARTEN": "none",
    "CERTIFICATE (VCE / TCE)": "secondary", "DIPLOMA (HVC / CTV / HTC)": "higher",
    "BACHELOR DEGREE": "higher", "MASTER DEGREE": "higher", "DOCTORAL DEGREE": "higher",
    "PRE-SCHOOL/KINDERGARTEN": "none", "SECONDARY(1-11)": "secondary",
    "PRIMARY VOCATIONAL": "secondary", "SECONDARY VOCATIONAL": "secondary",
    "ADULT EDUCATION": "primary", "VOCATIONAL HIGH SCHOOL": "secondary",
    "UNIVERSITY/COLLEGE/HIGHER": "higher",
    "Father not in the household": None, "Biological father not in the household": None,
    "No information": None,
    # French roster (Algeria)
    "ECOLE MATERNELLE/PRESCOLAIRE": "none", "PRIMAIRE": "primary", "MOYEN": "secondary",
    "SECONDAIRE": "secondary", "SUPERIEUR": "higher", "NSP": None, "NON REPONSE": None,
    "Père pas dans le ménage": None,
    # Spanish roster (Cuba)
    "EDUCACIÓN DE LA PRIMERA INFANCIA (PREESCOLAR)": "none", "PRIMARIA": "primary",
    "SECUNDARIA/ESC. DE OFICIO": "secondary", "PREUNIVERSITARIO": "secondary",
    "TÉCNICO MEDIO": "secondary", "SUPERIOR": "higher", "NO SABE": None, "NO RESPONDE": None,
    # French (Algeria, Tunisia)
    "Préscolaire ou Aucun": "none", "Primaire": "primary", "Moyen": "secondary",
    "Secondaire": "secondary", "Superieur": "higher", "NSP/Manquant": None,
    # Spanish (Cuba)
    "Primaria/Prescolar o ninguna": "primary", "Secundaria/Esc. ofic": "secondary",
    "Preuniversitario/Téc med.": "secondary", "Superior": "higher", "Ignorada/NS": None,
}  # fmt: skip


def test_mics_education_labels() -> None:
    for label, level in SEEN_LABELS.items():
        assert mics.edu_from_label(label) == level, label
    with pytest.raises(ValueError, match="unrecognized"):
        mics.edu_from_label("Koranic school")
    with pytest.raises(ValueError, match="joins levels"):
        mics.edu_from_label("None or higher")


def test_ipums_persons(tmp_path: Path) -> None:
    folder = tmp_path / "extract"
    folder.mkdir()
    pl.DataFrame(
        {
            "COUNTRY": [566, 566, 566, 76],
            "YEAR": [2006, 2006, 2006, 2010],
            "SAMPLE": [566200601, 566200601, 566200601, 76201001],
            "SERIAL": [1, 1, 1, 9],
            "PERNUM": [1, 2, 3, 1],
            "PERWT": [10.0, 10.0, 10.0, 30.0],
            "AGE": [45, 40, 12, 999],
            "SEX": [1, 2, 1, 2],
            "URBAN": [2, 2, 2, 1],
            "GEOLEV1": [566001, 566001, 566001, 76011],
            "EDATTAIN": [4, 2, 1, 9],
            "BIRTHYR": [1961, 1966, 1994, 9999],
            "CHBORN": [99, 3, 99, 98],
            "NATIVITY": [1, 2, 1, 0],
            "MOMLOC": [0, 0, 2, 0],
            "POPLOC": [0, 0, 1, 0],
        }
    ).write_csv(folder / "ipumsi_00001.csv")
    df = ipums.read_persons(ipums.find_extract(folder), {566: "NGA", 76: "BRA"})
    assert df.schema == pl.Schema(PERSONS)
    assert sorted(df["survey_id"].unique().to_list()) == ["IPUMS-566200601", "IPUMS-76201001"]
    assert df["iso3"].to_list() == ["NGA", "NGA", "NGA", "BRA"]
    child = df.row(2, named=True)
    assert (child["mother_edu"], child["father_edu"]) == ("primary", "higher")
    assert df["edu"].cast(pl.String).to_list() == ["higher", "primary", "none", None]
    assert df["children_ever_born"].to_list() == [None, 3, None, None]
    assert df["foreign_born"].to_list() == [False, True, False, None]
    assert df["age"].to_list() == [45, 40, 12, None]
    assert df["birth_year"].to_list() == [1961, 1966, 1994, None]
    assert df["urban"].to_list() == [True, True, True, False]
    assert df["edu_basis"].cast(pl.String).unique().to_list() == ["completed"]
    with pytest.raises(ValueError, match="no ISO3"):
        ipums.read_persons(ipums.find_extract(folder), {566: "NGA"})


def test_mics_folder_names() -> None:
    from marbles_pipeline.ingest.run import MICS_FOLDER

    m = MICS_FOLDER.match("MNG_2018_MICS6_v01_M")
    assert m and (m["iso3"], m["year"], m["round"]) == ("MNG", "2018", "6")
    assert MICS_FOLDER.match("Mongolia 2018") is None


def test_mics6_persons_parents_from_roster(tmp_path: Path) -> None:
    # Household 1: father (line 1), mother (2), child (3). Household 2: a child whose father
    # lives elsewhere. Mongolia's general school: grade 4 counts as primary.
    write_sav(
        tmp_path / "hl.sav",
        {
            "HH1": [1, 1, 1, 2, 2],
            "HH2": [1, 1, 1, 1, 1],
            "HL1": [1, 2, 3, 1, 2],
            "HL4": [1, 2, 2, 2, 1],
            "HL6": [40, 35, 6, 30, 3],
            "HH6": [1, 1, 1, 2, 2],
            "HH7": [1, 1, 1, 2, 2],
            "hhweight": [2.0, 2.0, 2.0, 1.0, 1.0],
            "HH5Y": [2018] * 5,
            "HL14": [None, None, 2, None, 1],
            "HL18": [None, None, 1, None, 0],
            "ED4": [1, 1, 1, 2, 2],
            "ED5A": [4, 1, 1, None, None],
            "ED5B": [3, 4, 1, None, None],
            "windex5": [5, 5, 5, 1, 1],
            "windex10": [10, 10, 10, 1, 1],
            "wscore": [1.2, 1.2, 1.2, -0.9, -0.9],
        },
        {
            "ED5A": {0: "ECE", 1: "SECONDARY SCHOOL", 4: "UNIVERSITY, INSTITUTE, COLLEGE",
                     8: "DK", 9: "NO RESPONSE"},
            "HH7": {1: "Ulaanbaatar", 2: "Western"},
        },
    )  # fmt: skip
    df = mics.read_persons(tmp_path, mics.MicsSurvey("MNG2018MICS6", "MNG", (2018, 2018)))
    assert df.schema == pl.Schema(PERSONS)
    rows = {r["person_id"]: r for r in df.to_dicts()}
    assert rows["1:1:1"]["edu"] == "higher"
    assert rows["1:1:2"]["edu"] == "primary"  # general school, grade 4
    assert (rows["1:1:3"]["mother_edu"], rows["1:1:3"]["father_edu"]) == ("primary", "higher")
    assert rows["1:1:3"]["birth_year"] == 2012
    assert rows["2:1:1"]["edu"] == "none"  # never attended
    assert (rows["2:1:2"]["mother_edu"], rows["2:1:2"]["father_edu"]) == ("none", None)
    assert rows["1:1:1"]["wealth_decile"] == 10


def _births(scores: list[float], quintiles: list[int]) -> pl.DataFrame:
    return pl.DataFrame(
        {"mother_id": [f"1:{i}:2" for i in range(len(scores))], "wealth_score": scores,
         "wealth_quintile": quintiles, "wealth_decile": [None] * len(scores),
         "mother_edu": ["primary"] * len(scores)},
        schema_overrides={"wealth_decile": pl.Int8},
    )  # fmt: skip


def test_wealth_deciles_follow_the_published_quintiles() -> None:
    # A survey that scores the poorest highest: the score runs against the quintiles.
    scores = [float(-i) for i in range(100)]
    persons = pl.DataFrame(
        {"wealth_score": scores, "wealth_quintile": [1 + i // 20 for i in range(100)],
         "weight": [1.0] * 100},
    )  # fmt: skip
    births = mics.add_wealth_deciles(_births([0.0, -55.0, -99.0], [1, 3, 5]), persons)
    assert births["wealth_decile"].to_list() == [1, 6, 10]


def test_mother_education_comes_from_her_roster_entry() -> None:
    births = _births([0.0, 1.0], [1, 2])
    persons = pl.DataFrame({"person_id": ["1:0:2"], "edu": ["higher"]})
    out = mics.mother_edu_from_roster(births, persons)
    assert out["mother_edu"].to_list() == ["higher", "primary"]
