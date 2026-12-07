import pytest

from marbles_pipeline import adult


def test_persistence_borrows_and_caps(monkeypatch: pytest.MonkeyPatch) -> None:
    ige = {"AAA": 0.3, "BBB": 0.5, "CCC": 0.7, "DDD": 0.95}
    monkeypatch.setattr(adult, "elasticities", lambda: ige)
    regions = {"AAA": "R1", "BBB": "R1", "CCC": "R1", "DDD": "R2", "EEE": "R1", "FFF": "R2"}
    out = adult.persistence(["AAA", "DDD", "EEE", "FFF", "GGG"], regions)
    assert out["AAA"]["r"] == 0.3 and out["AAA"]["basis"] == "country"
    assert out["DDD"]["r"] == adult.MAX_R  # capped
    assert out["EEE"]["basis"] == "region" and out["EEE"]["r"] == 0.5
    # R2 has one country: the pooled mean of the capped values.
    assert out["FFF"]["basis"] == "pooled"
    assert out["FFF"]["r"] == round((0.3 + 0.5 + 0.7 + adult.MAX_R) / 4, 4)
    assert out["GGG"]["basis"] == "pooled"
    assert out["EEE"]["rSd"] > out["AAA"]["rSd"]
