"""As-of (vintage) checks: nothing unreleased is used, under a ten-day lag or monthly releases, and back-filled rows
are never scored."""
import numpy as np
import pandas as pd
import pytest

from sneer import config as C
from sneer import basket as B
from sneer import proxy, tracker


def _weights():
    idx = pd.to_datetime(["2009-01-02", "2009-04-03"])
    return pd.DataFrame({"USD": [0.5, 0.6], "EUR": [0.5, 0.4]}, index=idx)


def test_weights_before_the_first_fit_are_flagged_backfilled():
    w = _weights()
    d = pd.to_datetime(["2008-12-15", "2009-01-05"])
    assert proxy.weights_asof(w, d).iloc[0].tolist() == [0.5, 0.5]   # back-filled with the first fit
    assert (d < w.index[0]).tolist() == [True, False]


def test_publication_lag_matches_the_documented_example():
    # The print for the week ending Fri 27 Nov 2026 appeared on Mon 7 Dec 2026.
    assert pd.Timestamp("2026-11-27") + pd.Timedelta(days=C.PUB_LAG_DAYS) == pd.Timestamp("2026-12-07")


def test_proxy_check_reports_the_vintage_case():
    p = C.ROOT / "output" / "tables" / "tracker_proxy_check.csv"
    if not p.exists():
        pytest.skip("run `make track OFFLINE=1` first")
    t = pd.read_csv(p)
    vint = t[t.iloc[:, 0].str.contains("vintage")]
    real = t[t.iloc[:, 0].str.contains(r"assumed lag\), 2009")]
    assert len(vint) == 4
    ten, monthly = (vint[vint.iloc[:, 0].str.contains(k)] for k in ("ten-day lag, 2009", "monthly releases, 2009"))
    assert "934 weeks" in ten.iloc[0, 0] and "934 weeks" in monthly.iloc[0, 0]
    assert round(float(ten.iloc[0]["rmse_pct"]), 3) == 0.061
    assert round(float(monthly.iloc[0]["rmse_pct"]), 3) == 0.073
    assert abs(float(vint.iloc[0]["rmse_pct"]) - float(real.iloc[0]["rmse_pct"])) < 0.005


def test_truncated_vintage_keeps_latest_available_print():
    days = pd.bdate_range("2026-11-16", "2026-12-08")
    s = pd.Series([140., 141.], index=pd.to_datetime(["2026-11-20", "2026-11-27"]))
    fx = pd.DataFrame({"USD": 1.3}, index=days)
    w = pd.DataFrame({"USD": [1.]}, index=[days[0]])
    d = proxy.daily_proxy(fx, s, w, ["USD"], lag_weeks=2)
    assert d.loc["2026-12-04", "anchor_week"] == s.index[0]
    assert d.loc["2026-12-07", "anchor_week"] == s.index[1]


def test_lag_boundary_sunday_and_monday():
    # The 27 Nov print counts from Mon 7 Dec, not from Sun 6 Dec.
    days = pd.date_range("2026-11-16", "2026-12-08")
    s = pd.Series([140., 141.], index=pd.to_datetime(["2026-11-20", "2026-11-27"]))
    fx = pd.DataFrame({"USD": 1.3}, index=days)
    w = pd.DataFrame({"USD": [1.]}, index=[days[0]])
    a = proxy.daily_proxy(fx, s, w, ["USD"], lag_weeks=2)["anchor_week"]
    assert a["2026-12-06"] == s.index[0] and a["2026-12-07"] == s.index[1]


def test_monthly_release_dates():
    # Every November 2026 week is released together, ten days after the last Friday of the month (27 Nov).
    nov = pd.to_datetime(["2026-11-06", "2026-11-13", "2026-11-20", "2026-11-27"])
    assert set(proxy.release_dates(nov, monthly=True)) == {pd.Timestamp("2026-12-07")}
    # October's last Friday is the 30th, so its prints stay the latest until 7 December.
    assert proxy.release_dates(pd.to_datetime(["2026-10-30"]), monthly=True)[0] == pd.Timestamp("2026-11-09")


def test_print_age_limit_covers_a_month_of_waiting():
    # Longest wait: 35 days between last Fridays, release up to 14 days after the later one.
    fridays = pd.date_range("2003-01-01", "2030-12-31", freq="LWOM-FRI")
    assert (fridays[1:] - fridays[:-1]).days.max() == 35
    assert C.MAX_PRINT_AGE_DAYS == 35 + 14 - 1


def _synthetic(seed=3, weeks=230):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2020-01-06", periods=5 * weeks)
    fx = pd.DataFrame(np.exp(np.cumsum(rng.normal(0, 0.003, (len(days), len(B.BASKET))), axis=0)),
                      index=days, columns=B.BASKET)
    true = np.arange(1, len(B.BASKET) + 1) / sum(range(1, len(B.BASKET) + 1))
    lns = (-np.log(fx) @ true).resample("W-FRI").mean()
    return fx, 100 * np.exp(lns + rng.normal(0, 0.0004, len(lns)))


def _nowcast(fx, sneer, day, monthly):
    P = B.weekly_panel(fx, sneer)
    W = B.rolling_oos(P, "changes")[1]
    w = tracker.tracker_weights({"panel": P, "rolling_weights": W}, as_published=True, monthly=monthly)
    return proxy.daily_proxy(fx, sneer, w, lag_weeks=2, monthly=monthly).loc[day, "ln_proxy"]


@pytest.mark.parametrize("monthly", [False, True])
@pytest.mark.parametrize("back", [1, 23, 61])
def test_unreleased_data_cannot_move_the_nowcast(monthly, back):
    """Corrupt every print not yet released on day D and every FX fix after D: the nowcast for D must not move."""
    fx, s = _synthetic()
    day = fx.index[-back]
    clean = _nowcast(fx, s, day, monthly)
    fx2, s2 = fx.copy(), s.copy()
    unreleased = proxy.release_dates(s.index, monthly) > day
    assert unreleased.any() and not unreleased.all()
    s2[unreleased] *= 1.5
    fx2.loc[fx2.index > day] *= 1.3
    assert _nowcast(fx2, s2, day, monthly) == clean
    # and the test has teeth: corrupting a print that WAS released does move it
    s3 = s.copy()
    s3.iloc[int((~unreleased).sum()) - 1] *= 1.01
    assert abs(_nowcast(fx, s3, day, monthly) - clean) > 1e-4
