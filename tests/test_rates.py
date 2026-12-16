"""Tests for the rates link: SORA parsing, the CIP formula and the Newey-West regression."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from sneer import rates as R

SORA_CSV = """MAS: Financial Database - Domestic Interest Rates

Domestic Interest Rates (Daily)
Jan 2026 to Dec 2026


SORA Value Date,,,SORA Publication Date,SORA
2026,Jan,30,02 Feb 2026,1.1092
,Feb,02,03 Feb 2026,1.1251
,,03,04 Feb 2026,-
,,04,05 Feb 2026,0.8908

" Note: SORA is the volume-weighted average rate of borrowing transactions."
"""


def test_parse_sora_carries_year_and_month_and_skips_dashes():
    s = R.parse_sora_csv(SORA_CSV)
    assert s.index.tolist() == pd.to_datetime(["2026-01-30", "2026-02-02", "2026-02-04"]).tolist()
    assert s.tolist() == [1.1092, 1.1251, 0.8908]


def test_cip_implied_rate_hand_computed():
    # S = 1.3000 S$ per US$, 3M points -78 pips -> F = 1.2922, F/S = 0.994; USD 4% Act/360, 91 days.
    # r_SGD = (0.994 x (1 + 0.04 x 91/360) - 1) x 365/91 = 0.0040505... x 4.01099 = 1.6246%
    got = R.cip_implied_sgd(pd.Series([1.30]), pd.Series([-78.0]), pd.Series([4.0]))[0]
    assert got == pytest.approx(1.6246, abs=1e-4)
    # no swap points: the SGD rate equals the USD rate restated from Act/360 to Act/365
    flat = R.cip_implied_sgd(pd.Series([1.30]), pd.Series([0.0]), pd.Series([4.0]))[0]
    assert flat == pytest.approx(4.0 * 365 / 360)


def test_ols_hac_matches_least_squares_and_white_at_zero_lags():
    rng = np.random.default_rng(3)
    x = rng.normal(size=200)
    y = 1.0 - 0.5 * x + rng.normal(scale=0.3, size=200)
    X = np.column_stack([np.ones(200), x])
    b, se, r2 = R.ols_hac(y, X, lags=0)
    np.testing.assert_allclose(b, np.linalg.lstsq(X, y, rcond=None)[0])
    u = y - X @ b
    inv = np.linalg.inv(X.T @ X)
    white = np.sqrt(np.diag(inv @ (X.T * u ** 2) @ X @ inv))           # HC0 sandwich
    np.testing.assert_allclose(se, white)
    assert 0 < r2 < 1
    _, se12, _ = R.ols_hac(y, X, lags=12)
    assert np.all(np.isfinite(se12))


def test_hac_does_not_treat_separate_years_as_adjacent_months():
    x = np.column_stack([np.ones(5), np.arange(5)])
    y = np.array([1., 5., 3., 1., 3.])
    dates = pd.date_range("2000-01-01", periods=5, freq="YS")
    np.testing.assert_allclose(R.ols_hac(y, x, 1, dates)[1], R.ols_hac(y, x, 0)[1])
