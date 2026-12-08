import math

import numpy as np

from marbles_pipeline.mortality import rural


def _published(beta: float, rho: float, urban: list[float], rural_mix: list[float]):
    """The seven marginal rates a survey would publish under the model, with tight intervals."""
    pi = rural.urban_fraction(urban, rural_mix)
    u, r = np.asarray(urban), np.asarray(rural_mix)
    p_urban = pi * u / (pi * u + (1 - pi) * r)
    base = 50.0
    by_q = [base * math.exp(beta * c) * (pu + (1 - pu) * math.exp(rho))
            for c, pu in zip(rural.CENTRED, p_urban, strict=True)]  # fmt: skip
    w = np.exp(beta * rural.CENTRED)
    by_u = [base * float(u @ w), base * math.exp(rho) * float(r @ w)]
    ci = lambda x: (x, x * 0.95, x * 1.05)  # noqa: E731
    return [ci(x) for x in by_q], [ci(x) for x in by_u]


def test_recovers_the_net_gradient_and_the_rural_ratio() -> None:
    urban = [0.03, 0.07, 0.15, 0.30, 0.45]
    rural_mix = [0.27, 0.26, 0.23, 0.15, 0.09]
    for beta, rho in ((0.5, 0.2), (1.2, 0.0), (0.8, -0.1)):
        by_q, by_u = _published(beta, rho, urban, rural_mix)
        fit = rural.fit_survey(by_q, by_u, urban, rural_mix)
        assert fit is not None
        assert abs(fit.beta - beta) < 1e-6 and abs(fit.rho - rho) < 1e-6
        assert fit.beta_var > 0 and fit.rho_var > 0


def test_urban_fraction_makes_each_quintile_a_fifth() -> None:
    urban = [0.03, 0.07, 0.15, 0.30, 0.45]
    rural_mix = [0.27, 0.26, 0.23, 0.15, 0.09]
    pi = rural.urban_fraction(urban, rural_mix)
    shares = [pi * a + (1 - pi) * b for a, b in zip(urban, rural_mix, strict=True)]
    assert max(abs(s - 0.2) for s in shares) < 0.01


def test_skips_surveys_where_towns_and_countryside_look_alike() -> None:
    flat = [0.2] * 5
    by_q, by_u = _published(0.5, 0.2, [0.21, 0.2, 0.2, 0.2, 0.19], flat)
    assert rural.fit_survey(by_q, by_u, flat, flat) is None
