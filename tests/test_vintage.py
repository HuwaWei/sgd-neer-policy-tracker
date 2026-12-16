"""As-of (vintage) checks: assume a ten-day publication lag, and back-filled rows are never scored."""
import pandas as pd
import pytest

from sneer import config as C
from sneer import proxy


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
    assert len(vint) == 2
    assert abs(float(vint.iloc[0]["rmse_pct"]) - float(real.iloc[0]["rmse_pct"])) < 0.005


def test_truncated_vintage_keeps_latest_available_print():
    days = pd.bdate_range("2026-11-16", "2026-12-08")
    s = pd.Series([140., 141.], index=pd.to_datetime(["2026-11-20", "2026-11-27"]))
    fx = pd.DataFrame({"USD": 1.3}, index=days)
    w = pd.DataFrame({"USD": [1.]}, index=[days[0]])
    d = proxy.daily_proxy(fx, s, w, ["USD"], lag_weeks=2)
    assert d.loc["2026-12-04", "anchor_week"] == s.index[0]
    assert d.loc["2026-12-07", "anchor_week"] == s.index[1]
