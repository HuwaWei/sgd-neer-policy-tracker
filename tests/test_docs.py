"""The numbers quoted in the README and the MAS preview match the committed results."""
import json

import pandas as pd
import pytest

from sneer import config as C

T = C.ROOT / "output" / "tables"
README = (C.ROOT / "README.md").read_text(encoding="utf-8")
PREVIEW = (C.ROOT / "docs" / "mas_preview_2027-01.md").read_text(encoding="utf-8")
SUMMARY = json.loads((T / "tracker_summary.json").read_text())

# The research notes describe the 8 December study. A newer vintage regenerates the tables but not the notes.
pytestmark = pytest.mark.skipif(SUMMARY["date"] != "2026-12-08", reason="outputs are not the dated 8 Dec study")


def test_usdsgd_levels():
    steps = json.loads((T / "band_usdsgd.json").read_text())["by_step_size"]
    for step, levels in (("0.50pp", ("1.2874", "1.3134", "1.3399")), ("0.60pp", ("1.2748", "1.3006", "1.3269"))):
        for edge, level in zip(("ceiling", "mid", "floor"), levels, strict=True):
            assert f"{steps[step][edge]['usdsgd_est']:.4f}" == level
            assert level in README and level in PREVIEW
    jan = steps["0.50pp"]["at_2027-01-29"]
    assert f"{jan['ceiling']:.4f} / {jan['mid']:.4f} / {jan['floor']:.4f}" in PREVIEW


def test_band_reading_and_wording_agreement():
    band = json.loads((T / "band_summary.json").read_text())
    assert band["statements_agree"] == "48/55" and "48 of 55" in README
    assert f"{SUMMARY['pos_est']:+.2f}" == "+0.75" and "**+0.75**" in README
    assert f"{SUMMARY['to_ceiling_pct_est']:.2f}% / {SUMMARY['to_floor_pct_est']:.2f}%" in README


def test_nowcast_errors():
    t = pd.read_csv(T / "tracker_proxy_check.csv", index_col=0)["rmse_pct"]
    ten = t[t.index.str.contains("ten-day lag, 2009-2026 .934 weeks")].iloc[0]
    monthly = t[t.index.str.contains("monthly releases, 2009-2026 .934 weeks")].iloc[0]
    assert (f"{ten:.3f}", f"{monthly:.3f}") == ("0.061", "0.073")
    assert "0.061% over 934 weeks" in README and "0.073%" in README


def test_ringgit_sensitivity_in_the_preview():
    w = pd.read_csv(T / "basket_weights.csv", index_col=0).loc["MYR", "changes_last156w"]
    assert f"{w:.1f}%" == "10.1%" and "10.1%" in PREVIEW
