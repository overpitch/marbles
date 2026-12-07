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
