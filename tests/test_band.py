"""Tests for the band model (structure, hand-computed mid path, recovery) and the daily proxy."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from sneer import band as BD
from sneer import proxy as X


def _dec(rows):
    cols = ["date", "slope_change", "slope_size", "width_change", "centre_change", "centre_level"]
    df = pd.DataFrame(rows, columns=cols)
    df["mas_slope_text"] = ""
    df["off_cycle"] = False
    df["stance"] = "unchanged"
    return df


# 2001-07 zero; 2002-01 re-centre at prevailing (model start); 2004-04 unqualified increase;
# 2005-04 increase slightly; 2005-10 increase very slightly; 2006-04 re-centre below prevailing;
# 2006-10 widen; 2007-04 reduce slightly + narrow.
DEC = _dec([
    ("2001-07-12", "set_zero", "", "none", "none", ""),
    ("2002-01-02", "none", "", "none", "down", "prevailing"),
    ("2004-04-12", "increase", "", "none", "none", ""),
    ("2005-04-12", "increase", "slightly", "none", "none", ""),
    ("2005-10-11", "increase", "very slightly", "none", "none", ""),
    ("2006-04-11", "none", "", "none", "up", "below_prevailing"),
    ("2006-10-10", "none", "", "widen", "none", ""),
    ("2007-04-10", "decrease", "slightly", "narrow", "none", ""),
])
END = pd.Timestamp("2008-01-04")


def test_structure_maps_mas_wording():
    st = BD.build_structure(DEC, END)
    assert st.params == ["delta", "lvl_2004_04", "mid_2006_04"]
    coef = {s.date().isoformat(): c.tolist() for s, _, c in st.slope_regimes}
    assert coef["2001-07-12"] == [0, 0, 0]          # set at 0%
    assert coef["2004-04-12"] == [0, 1, 0]          # unqualified: new free level
    assert coef["2005-04-12"] == [1, 1, 0]          # + delta
    assert coef["2005-10-11"] == [1.5, 1, 0]        # + delta/2 ("very slightly")
    assert coef["2007-04-10"] == [0.5, 1, 0]        # - delta
    assert [a["kind"] for a in st.anchors] == ["prevailing", "below_prevailing"]
    assert st.anchors[1]["free_param"] == "mid_2006_04"
    kinds = [(s.date().isoformat(), k) for s, _, k in st.width_regimes]
    assert ("2006-10-10", "wide") in kinds and ("2007-04-10", "base") in kinds


def test_mid_path_hand_computed():
    st = BD.build_structure(DEC, END)
    st.anchors[0]["level"] = np.log(100.0)
    theta = np.array([0.005, 0.02, np.log(101.0)])   # delta 0.5pp, level 2% p.a., Apr-2006 mid = ln 101
    fit = BD.BandFit(st, theta, pd.Series(dtype=float), pd.Series(dtype=bool))
    t = pd.Timestamp("2005-01-12")
    # 2002-01-02 .. 2004-04-12 at 0%, then 2% p.a. until 2005-01-12 (275 days)
    expected = np.log(100.0) + 0.02 * 275 / 365.25
    assert fit.mid([t])[0] == pytest.approx(expected, abs=1e-12)
    t2 = pd.Timestamp("2006-07-10")                   # 90 days after the free re-centring, slope 2.75%
    assert fit.mid([t2])[0] == pytest.approx(np.log(101.0) + 0.0275 * 90 / 365.25, abs=1e-12)


def test_fit_recovers_parameters():
    st = BD.build_structure(DEC, END)
    st.anchors[0]["level"] = np.log(100.0)
    theta = np.array([0.006, 0.02, np.log(106.0)])   # Apr-2006 re-centring up, above the old path (~104.9)
    fridays = pd.date_range("2002-01-11", END, freq="W-FRI")
    wk = pd.DataFrame({"t": fridays - pd.Timedelta(days=2)}, index=fridays)
    fit0 = BD.BandFit(st, theta, pd.Series(dtype=float), pd.Series(dtype=bool))
    noise = 0.002 * np.sin(np.arange(len(wk)))        # mean-zero, deterministic
    wk["y"] = fit0.mid(wk["t"]) + noise
    wk["decision_week"] = False
    free = BD.fit_band(st, wk)
    np.testing.assert_allclose(free.theta, theta, atol=5e-4)
    fixed = BD.fit_band(st, wk, delta=0.006)
    assert fixed.theta[0] == 0.006
    np.testing.assert_allclose(fixed.theta[1:], theta[1:], atol=5e-4)


def _synthetic_weeks(st, theta):
    fridays = pd.date_range("2002-01-11", END, freq="W-FRI")
    wk = pd.DataFrame({"t": fridays - pd.Timedelta(days=2)}, index=fridays)
    fit0 = BD.BandFit(st, theta, pd.Series(dtype=float), pd.Series(dtype=bool))
    wk["y"] = fit0.mid(wk["t"]) + 0.002 * np.sin(np.arange(len(wk)))
    wk["decision_week"] = False
    return wk


def test_direction_constraints_rows():
    st = BD.build_structure(DEC, END)
    st.anchors[0]["level"] = np.log(100.0)
    st.anchors[1]["prevailing"] = np.log(107.0)
    A, b = BD.direction_constraints(st)
    # rows: Apr 2004 increase (lvl above the 0% before it), Apr 2006 re-centre up, Apr 2006 below prevailing
    assert A.shape == (3, 3)
    np.testing.assert_allclose(A[0], [0, 1, 0]); assert b[0] == pytest.approx(BD.MIN_MOVE)
    assert A[1][2] == 1.0 and A[1][1] < 0 and A[1][0] < 0          # mid minus the old path
    np.testing.assert_allclose(A[2], [0, 0, -1]); assert b[2] == pytest.approx(-(np.log(107.0) - BD.MIN_MOVE))
    theta = np.array([0.006, 0.02, np.log(106.0)])
    assert np.all(A @ theta >= b)                                    # the true values meet every direction


def test_fit_keeps_mas_stated_directions():
    """Data that pull the Apr 2006 mid below the old path: the plain fit would re-centre down although MAS
    said up; the constrained fit stops at the old path plus 1bp."""
    st = BD.build_structure(DEC, END)
    st.anchors[0]["level"] = np.log(100.0)
    wk = _synthetic_weeks(st, np.array([0.006, 0.02, np.log(103.0)]))   # old path ~104.9: a move down
    A, b = BD.direction_constraints(st)
    Z, seg, off = BD.design(st, wk["t"])
    plain = BD._solve(Z, wk["y"].values - off, 0.006)
    assert not np.all(A @ plain >= b - 1e-12)
    fit = BD.fit_band(st, wk, delta=0.006)
    assert np.all(A @ fit.theta >= b - 1e-10)
    assert (A[1] @ fit.theta - b[1]) == pytest.approx(0.0, abs=1e-10)    # binding: exactly 1bp above the old path


def test_position_formula_and_half_width_path():
    assert BD.position(np.array([np.log(102.0)]), np.array([np.log(100.0)]), np.array([0.02]))[0] == \
        pytest.approx(np.log(1.02) / 0.02)
    st = BD.build_structure(DEC, END)
    hw = BD.half_width_path(st, pd.to_datetime(["2006-01-02", "2006-12-01", "2007-06-01"]), 0.02, 0.025)
    assert hw.tolist() == [0.02, 0.025, 0.02]


def test_statement_rules():
    idx = pd.date_range("2020-01-03", periods=30, freq="W-FRI")
    wk = pd.DataFrame({"t": idx - pd.Timedelta(days=2), "decision_week": False}, index=idx)
    pos = pd.Series(0.6, index=idx)
    dec = pd.DataFrame({"date": ["2020-01-01", "2020-04-15", "2020-07-15"]})
    labels = pd.DataFrame({"date": ["2020-04-15", "2020-07-15"], "period_label": ["upper", "lower"],
                           "current_label": ["top", "mid"]})
    sc = BD.score_statements(pos, labels, dec, wk).set_index(["date", "kind"])["agree"]
    assert sc.loc[(pd.Timestamp("2020-04-15").date(), "period")]           # 0.6 > 0: upper
    assert sc.loc[(pd.Timestamp("2020-04-15").date(), "current")]          # 0.6 > 0.5: top
    assert not sc.loc[(pd.Timestamp("2020-07-15").date(), "period")]       # not lower
    assert not sc.loc[(pd.Timestamp("2020-07-15").date(), "current")]      # |0.6| >= 0.5: not mid


def test_daily_proxy_chain_links_to_last_weekly_print():
    days = pd.bdate_range("2026-01-05", "2026-01-16")             # two weeks, Mon-Fri
    usd = np.linspace(1.30, 1.25, len(days))                       # S$ per USD
    fx = pd.DataFrame({"USD": usd}, index=days)
    week1 = np.log(1 / usd[:5]).mean()
    sneer = pd.Series([np.exp(4.9), np.exp(4.95)], index=pd.to_datetime(["2026-01-09", "2026-01-16"]))
    W = pd.DataFrame({"USD": [1.0]}, index=[pd.Timestamp("2025-01-03")])
    out = X.daily_proxy(fx, sneer, W, ccys=["USD"])
    mon = pd.Timestamp("2026-01-12")
    assert out.loc[mon, "anchor_week"] == pd.Timestamp("2026-01-09")
    assert out.loc[mon, "ln_proxy"] == pytest.approx(4.9 + np.log(1 / usd[5]) - week1)
    assert pd.Timestamp("2026-01-09") not in out.index or out.loc["2026-01-09", "anchor_week"] < pd.Timestamp("2026-01-09")


def test_weights_asof_uses_last_reestimation():
    W = pd.DataFrame({"USD": [0.2, 0.3]}, index=pd.to_datetime(["2020-01-03", "2020-04-03"]))
    got = X.weights_asof(W, pd.to_datetime(["2019-12-01", "2020-03-01", "2020-04-03", "2020-06-01"]))
    assert got["USD"].tolist() == [0.2, 0.2, 0.3, 0.3]


def test_label_supported_by_mas_text():
    assert BD.label_supported("upper", "the S$NEER fluctuated within the Upper Half of the policy band")
    assert BD.label_supported("mid", "it has hovered slightly above the mid-point of the new policy band")
    assert BD.label_supported("top", "is currently close to the top of the policy band")
    assert not BD.label_supported("lower", "the S$NEER fluctuated within the upper half")
    assert not BD.label_supported("mid", "")



def test_daily_proxy_real_time_lag_anchors_two_prints_back():
    days = pd.bdate_range("2026-01-05", "2026-01-23")             # three weeks, Mon-Fri
    usd = np.linspace(1.30, 1.25, len(days))
    fx = pd.DataFrame({"USD": usd}, index=days)
    sneer = pd.Series(np.exp([4.9, 4.95, 5.0]), index=pd.to_datetime(["2026-01-09", "2026-01-16", "2026-01-23"]))
    W = pd.DataFrame({"USD": [1.0]}, index=[pd.Timestamp("2025-01-03")])
    out = X.daily_proxy(fx, sneer, W, ccys=["USD"], lag_weeks=2)
    mon3 = pd.Timestamp("2026-01-19")                             # week 3: latest print known is week 1
    assert out.loc[mon3, "anchor_week"] == pd.Timestamp("2026-01-09")
    week1 = np.log(1 / usd[:5]).mean()
    assert out.loc[mon3, "ln_proxy"] == pytest.approx(4.9 + np.log(1 / usd[10]) - week1)
    assert pd.Timestamp("2026-01-12") not in out.index           # week 2 has no print two weeks back
