"""Tests for the daily tracker: weights hand-over, summary maths and event-window alignment."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from sneer import tracker as T


def test_tracker_weights_add_latest_fit_after_last_mas_week():
    rng = np.random.default_rng(0)
    fridays = pd.date_range("2020-01-03", periods=200, freq="W-FRI")
    x = np.cumsum(rng.normal(0, 0.01, (200, 2)), axis=0)
    P = pd.DataFrame(x, index=fridays, columns=["USD", "EUR"])
    P["y"] = 0.6 * P["USD"] + 0.4 * P["EUR"]                     # exact basket
    rolling = pd.DataFrame({"USD": [0.5], "EUR": [0.5]}, index=[fridays[156]])
    W = T.tracker_weights({"panel": P, "rolling_weights": rolling})
    assert W.index[-1] == fridays[-1] + pd.Timedelta(days=1)      # applies only after the last print
    np.testing.assert_allclose(W.iloc[-1].values, [0.6, 0.4], atol=1e-6)
    assert W.iloc[0].tolist() == [0.5, 0.5]                       # earlier weights untouched


def test_summary_changes_and_distances():
    days = pd.bdate_range("2026-10-01", "2026-11-30")
    ln = np.log(140.0) + 0.0001 * np.arange(len(days))          # +1bp a day
    mid = np.log(139.0)
    daily = pd.DataFrame({"ln_proxy": ln, "proxy": np.exp(ln), "mid_est": np.exp(mid),
                          "upper_est": np.exp(mid + 0.02), "lower_est": np.exp(mid - 0.02),
                          "pos_est": (ln - mid) / 0.02, "pos_est_p10": 0.0, "pos_est_p90": 1.0}, index=days)
    sneer = pd.Series([140.0], index=[pd.Timestamp("2026-11-27")])
    tab = T.summary_table(daily, sneer, 1.25)["value"]
    # 30 Nov is a Monday: 7 calendar days back is Mon 23 Nov (5 business days), 30 days back is Fri 30 Oct (21)
    assert tab["Change over 1 week / 1 month (7 / 30 calendar days)"] == "+0.05% / +0.21%"
    up = 100 * (mid + 0.02 - ln[-1])
    down = 100 * (ln[-1] - mid + 0.02)
    assert tab["Distance to ceiling / floor (ESTIMATE)"] == f"{up:.2f}% / {down:.2f}%"
    assert up + down == pytest.approx(4.0)                        # full width of a +/-2% band
    assert tab["Slope of band (ESTIMATE)"] == "1.25% p.a."


def test_event_window_alignment():
    days = pd.bdate_range("2026-01-01", periods=60)
    usd = 1.30 * np.exp(-0.001 * np.arange(60))                   # S$ per USD, SGD +0.1% a day
    fx = pd.DataFrame({"USD": usd}, index=days)
    W = pd.DataFrame({"USD": [1.0]}, index=[pd.Timestamp("2025-01-01")])
    pos = pd.Series(np.linspace(-1, 1, 60), index=days)
    # a Wednesday, and a Saturday (reaction lands on the following Monday)
    dec = pd.DataFrame({"date": ["2026-01-28", "2026-01-31"], "stance": ["tighten", "unchanged"],
                        "slope_change": ["increase", "none"], "centre_change": ["none", "none"],
                        "off_cycle": [False, True]})
    paths, ev = T.event_study(fx, dec, W, pos)
    assert len(ev) == 2
    p = paths[paths["date"] == pd.Timestamp("2026-01-28").date()].set_index("h")
    assert p.index.min() == -10 and p.index.max() == 20
    assert p.loc[-1, "move_pct"] == 0.0                           # relative to t-1
    assert p.loc[0, "move_pct"] == pytest.approx(0.1)             # one day of +0.1%
    assert p.loc[20, "move_pct"] == pytest.approx(2.1)
    assert p.loc[0, "pos"] == pos.loc["2026-01-28"]
    sat = paths[paths["date"] == pd.Timestamp("2026-01-31").date()].set_index("h")
    k0 = days.get_loc(pd.Timestamp("2026-02-02"))                 # Monday after
    assert sat.loc[0, "pos"] == pos.iloc[k0]
    assert ev.loc[pd.Timestamp("2026-01-28").date(), "kind"] == "slope"
