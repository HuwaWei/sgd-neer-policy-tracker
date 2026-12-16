"""Tests for the simplex-constrained least-squares solver and the basket plumbing.

Hand-checked toy cases use an orthonormal design. Then ||y - Xw||^2 = ||b - w||^2 + const for
y = Xb, so the constrained solution is the Euclidean projection of b onto the simplex
{w >= 0, sum w = 1}, which can be worked out by hand:
  b = (0.5, 0.4, 0.4): sum 1.3, subtract tau = 0.3/3 = 0.1 from each -> (0.4, 0.3, 0.3), all >= 0.
  b = (1.2, -0.2):     tau = 0 gives (1.2, -0.2); w2 < 0, so drop it -> (1, 0).
  b = (0.7, 0.5, -0.1): drop w3, then tau = (1.2-1)/2 = 0.1 -> (0.6, 0.4, 0).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from sneer import basket as B


def _orthonormal(n: int, k: int, seed: int = 0) -> np.ndarray:
    q, _ = np.linalg.qr(np.random.default_rng(seed).standard_normal((n, k)))
    return q


@pytest.mark.parametrize("b, expected", [
    ([0.5, 0.4, 0.4], [0.4, 0.3, 0.3]),
    ([1.2, -0.2], [1.0, 0.0]),
    ([0.7, 0.5, -0.1], [0.6, 0.4, 0.0]),
    ([0.2, 0.3, 0.5], [0.2, 0.3, 0.5]),      # already feasible: unchanged
])
def test_hand_checked_simplex_projection(b, expected):
    X = _orthonormal(40, len(b))
    w, a = B.simplex_ls(X, X @ np.array(b), intercept=False)
    assert a == 0.0
    np.testing.assert_allclose(w, expected, atol=1e-8)


def test_recovers_weights_and_intercept():
    rng = np.random.default_rng(1)
    X = np.cumsum(rng.standard_normal((300, 5)) * 0.01, axis=0)
    w_true = np.array([0.4, 0.25, 0.2, 0.15, 0.0])
    y = 0.02 + X @ w_true
    w, a = B.simplex_ls(X, y, intercept=True)
    np.testing.assert_allclose(w, w_true, atol=1e-8)
    assert a == pytest.approx(0.02, abs=1e-10)
    assert w.sum() == pytest.approx(1.0) and (w >= 0).all()


def test_constrained_beats_any_feasible_point():
    rng = np.random.default_rng(2)
    X, y = rng.standard_normal((200, 6)), rng.standard_normal(200)
    w, _ = B.simplex_ls(X, y, intercept=False)
    best = ((y - X @ w) ** 2).sum()
    for _ in range(500):  # random feasible points never do better
        v = rng.dirichlet(np.ones(6))
        assert ((y - X @ v) ** 2).sum() >= best - 1e-9


def _daily(values: dict, start="2026-01-05") -> pd.DataFrame:
    idx = pd.bdate_range(start, periods=len(next(iter(values.values()))))
    return pd.DataFrame(values, index=idx)


def test_weekly_panel_averages_logs_and_labels_friday():
    # one week Mon 5 Jan - Fri 9 Jan 2026, S$ per unit; the model uses 1/x (foreign per S$)
    fx = _daily({"USD": [1.25, 1.25, 1.30, 1.30, 1.30], "EUR": [1.5] * 5})
    sneer = pd.Series([140.0], index=[pd.Timestamp("2026-01-09")])
    p = B.weekly_panel(fx, sneer, ccys=["USD", "EUR"], start="2026-01-01")
    assert list(p.index) == [pd.Timestamp("2026-01-09")]
    expected = np.mean(np.log(1 / np.array([1.25, 1.25, 1.30, 1.30, 1.30])))
    assert p.loc["2026-01-09", "USD"] == pytest.approx(expected)
    assert p.loc["2026-01-09", "y"] == pytest.approx(np.log(140.0))


def test_weekly_panel_drops_thin_weeks():
    fx = _daily({"USD": [1.25, 1.25, np.nan, np.nan, np.nan]})  # only 2 fixes that week
    sneer = pd.Series([140.0], index=[pd.Timestamp("2026-01-09")])
    assert B.weekly_panel(fx, sneer, ccys=["USD"], start="2026-01-01").empty


def test_trade_weights_use_prior_year_and_fold_pegs_into_usd():
    months = pd.period_range("2024-01", "2025-12", freq="M")
    t = pd.DataFrame(0.0, index=months, columns=B.BASKET + B.USD_PEGS + ["TOTAL"])
    t.loc["2024-01":"2024-12", "USD"] = 1.0
    t.loc["2024-01":"2024-12", "HKD"] = 1.0       # pegged: added to USD
    t.loc["2024-01":"2024-12", "EUR"] = 2.0
    t.loc["2025-01":"2025-12", "EUR"] = 1.0
    tw = B.trade_weights(t)
    assert tw.loc[2025, "USD"] == pytest.approx(0.5) and tw.loc[2025, "EUR"] == pytest.approx(0.5)
    assert tw.loc[2026, "EUR"] == pytest.approx(1.0)   # 2026 weights come from 2025 trade
    assert 2024 not in tw.index                        # no weights without a prior year


def test_rolling_oos_is_exact_for_an_exact_basket():
    rng = np.random.default_rng(3)
    n, ccys = 260, ["USD", "EUR", "CNY"]
    X = np.cumsum(rng.standard_normal((n, 3)) * 0.005, axis=0)
    w = np.array([0.5, 0.3, 0.2])
    idx = pd.date_range("2020-01-03", periods=n, freq="W-FRI")
    panel = pd.DataFrame(X, index=idx, columns=ccys).assign(y=0.1 + X @ w)
    for mode in ("levels", "changes"):
        pred, wts = B.rolling_oos(panel, mode, window=104, step=13, ccys=ccys)
        assert pred["dev_anchored"].abs().max() < 1e-9
        np.testing.assert_allclose(wts.values, np.tile(w, (len(wts), 1)), atol=1e-7)
    summ = B.oos_summary(pred)
    assert summ["oos_r2_changes"] == pytest.approx(1.0)


def test_every_origin_errors_exact_basket_and_no_look_ahead():
    rng = np.random.default_rng(3)
    idx = pd.date_range("2015-01-02", periods=60, freq="W-FRI")
    X = np.cumsum(rng.normal(0, 0.01, (60, 2)), axis=0)
    P = pd.DataFrame(X, index=idx, columns=["USD", "EUR"])
    P["y"] = 0.7 * P["USD"] + 0.3 * P["EUR"]
    good = pd.DataFrame({"USD": [0.7], "EUR": [0.3]}, index=[idx[20]])
    e = B.every_origin_errors(P, good, horizons=(1, 4), ccys=["USD", "EUR"])
    assert e.loc[1, "weeks"] == 60 - 1 - 19                    # anchors 19..58: first anchor is week 19
    assert e["rmse_pct"].max() < 1e-10                             # exact basket: no error at any horizon
    # weights dated week 40 must not be used from anchors before week 39
    two = pd.DataFrame({"USD": [0.7, 0.0], "EUR": [0.3, 1.0]}, index=[idx[20], idx[40]])
    a = B.every_origin_errors(P.iloc[:40], two, horizons=(1,), ccys=["USD", "EUR"])
    assert a.loc[1, "rmse_pct"] < 1e-10


def test_last_incomplete_block_counts_each_horizon():
    dates = pd.date_range("2006-01-06", periods=156 + 935, freq="W-FRI")
    x = np.random.default_rng(9).normal(size=(len(dates), 3)).cumsum(axis=0) * 0.001
    panel = pd.DataFrame(x, index=dates, columns=["USD", "EUR", "y"])
    pred, _ = B.rolling_oos(panel, "changes", ccys=["USD", "EUR"])
    stats = B.oos_summary(pred)
    assert [stats[f"h{h}_n"] for h in (1, 2, 4, 13)] == [72, 72, 72, 71]
