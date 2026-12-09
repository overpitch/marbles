import math

import polars as pl

from marbles_pipeline.fertility import by_wealth


def test_slope_recovers_a_log_linear_gradient() -> None:
    births = [3000.0 * math.exp(0.8 * c) for c in by_wealth.CENTRED]
    assert abs(by_wealth.slope(births) - 0.8) < 1e-12
    assert by_wealth.slope([4.0] * 5) == 0.0


def test_fit_reads_the_curve_and_shrinks_country_offsets() -> None:
    rows = []
    for i in range(40):
        t = 1.5 + 0.12 * i
        rows.append({"survey_id": f"S{i}", "iso3": f"C{i % 20:02d}", "year": 2000 + i,
                     "tfr": t, "beta": 0.6})  # fmt: skip
    rows.append({"survey_id": "X", "iso3": "XXX", "year": 2010, "tfr": 3.0, "beta": 1.6})
    fit = by_wealth.fit_gradient(pl.DataFrame(rows))
    # The curve sits near the common slope; the outlier's own offset is shrunk by half.
    assert abs(fit.curve(5.5) - 0.6) < 0.01
    assert fit.curve(3.0) > fit.curve(5.5)
    off = fit.offsets["XXX"]
    assert 0.3 < off < 0.6
    assert fit.beta("XXX", 3.0) > fit.beta("ZZZ", 3.0)
    assert fit.sd("XXX") < fit.sd("ZZZ")
    lo, hi = by_wealth.BETA_BOUNDS
    assert lo <= fit.beta("ZZZ", 0.9) <= hi
