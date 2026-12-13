"""Tests for the band in USD/SGD terms."""
from __future__ import annotations

import math

import pytest

from sneer import usdsgd as U


def test_edges_map_one_for_one_and_ceiling_is_lowest_usdsgd():
    lv = U.band_levels(proxy=142.0, mid=140.0, usdsgd=1.30)
    hw = 0.02
    up = math.log(140.0) + hw - math.log(142.0)
    assert lv["ceiling"]["usdsgd_est"] == pytest.approx(1.30 * math.exp(-up), abs=1e-4)
    assert lv["ceiling"]["usdsgd_est"] < lv["mid"]["usdsgd_est"] < lv["floor"]["usdsgd_est"]
    # edges are 4% apart in log terms whatever the rate
    span = math.log(lv["floor"]["usdsgd_est"] / lv["ceiling"]["usdsgd_est"])
    assert span == pytest.approx(0.04, abs=2e-4)
    assert lv["ceiling"]["distance_pct_est"] - lv["floor"]["distance_pct_est"] == pytest.approx(4.0, abs=1e-3)


def test_at_the_proxy_the_rate_is_unchanged():
    lv = U.band_levels(proxy=140.0, mid=140.0, usdsgd=1.30)
    assert lv["mid"]["usdsgd_est"] == pytest.approx(1.30)
    assert lv["pos_est"] == 0


def test_roll_forward_moves_mid_at_the_slope():
    p, m = U.roll_forward(142.0, 140.0, 1.25, 365, basket_move_pct=0.1)
    assert m == pytest.approx(140.0 * math.exp(0.0125))
    assert p == pytest.approx(142.0 * math.exp(0.001))


def test_translate_matches_summary_on_its_own_date():
    summary = {"date": "2026-12-08", "proxy": 142.214,
               "delta_sensitivity": {"0.50pp": {"slope_est_pct_pa": 1.25, "mid_est": 140.095,
                                                "to_ceiling_pct_est": 0.499}}}
    r = U.translate(summary, usdsgd=1.30, asof="2026-12-08")["by_step_size"]["0.50pp"]
    assert r["ceiling"]["distance_pct_est"] == pytest.approx(0.499, abs=2e-3)
    with pytest.raises(ValueError):
        U.translate(summary, 1.30, "2026-12-01")
