"""Parser tests on small synthetic fixtures, plus checks on the cached MAS files when present."""
from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
import pytest

from sneer import config as C
from sneer import parse

FIX = Path(__file__).parent / "fixtures"


def test_decisions_fixture():
    df = parse.parse_decisions((FIX / "decisions_snippet.html").read_text())
    assert list(df["date"].astype(str)) == ["2001-02-22", "2010-10-14", "2020-03-30", "2022-07-14"]
    r = df.set_index(df["date"].astype(str))
    assert r.loc["2022-07-14", "off_cycle"] and not r.loc["2020-03-30", "off_cycle"]
    assert r.loc["2022-07-14", ["slope_change", "centre_change", "stance"]].tolist() == ["none", "up", "tighten"]
    assert r.loc["2020-03-30", ["slope_change", "centre_change", "centre_level", "stance"]].tolist() == [
        "set_zero", "down", "prevailing", "ease"]
    assert r.loc["2010-10-14", ["slope_change", "slope_size", "width_change"]].tolist() == [
        "increase", "slightly", "widen"]
    # footnote text must not leak into the date or the policy cells
    assert r.loc["2001-02-22", "stance"] == "unchanged"
    assert r.loc["2001-02-22", "statement_url"].endswith("/2001/d")


def test_unknown_policy_text_raises():
    with pytest.raises(ValueError):
        parse._slope("Tilt sideways")


def test_fx_fixture_units_and_dates():
    df = parse.parse_fx_csv((FIX / "fx_snippet.csv").read_text())
    assert list(df.index) == [pd.Timestamp("2026-01-30"), pd.Timestamp("2026-02-02"), pd.Timestamp("2026-02-03")]
    assert df.loc["2026-01-30", "USD"] == pytest.approx(1.25)        # per 1 unit, unchanged
    assert df.loc["2026-01-30", "JPY"] == pytest.approx(0.008)       # per 100 units -> per unit
    assert math.isnan(df.loc["2026-02-02", "JPY"])                    # blank stays missing
    inv = parse.foreign_per_sgd(df)
    assert inv.loc["2026-01-30", "USD"] == pytest.approx(0.8)        # USD per S$
    assert inv.loc["2026-01-30", "KRW"] == pytest.approx(100 / 0.09)  # KRW per S$


def test_sneer_parse_sorted_fridays():
    payload = {"elements": [{"date": "2026-11-27", "value": 142.05}, {"date": "2026-11-20", "value": 141.97}]}
    s = parse.parse_sneer(payload)
    assert s.index.is_monotonic_increasing and (s.index.day_of_week == 4).all()
    assert s.loc["2026-11-27"] == 142.05            # a fixed past print, so new weeks don't break it


@pytest.mark.skipif(not (C.RAW / "mas_past_policy_decisions.html").exists(), reason="raw page not downloaded")
def test_cached_decisions_page():
    df = parse.load_decisions()
    assert len(df) >= 63 and str(df["date"].iloc[0]) == "2001-02-22"
    off = set(df.loc[df["off_cycle"], "date"].astype(str))
    assert {"2001-10-10", "2015-01-28", "2022-01-25", "2022-07-14"} <= off
    r = df.set_index(df["date"].astype(str))
    assert r.loc["2026-07-27", ["slope_change", "slope_size"]].tolist() == ["increase", "very slightly"]
    assert r.loc["2026-10-14", "stance"] == "unchanged"


def test_committed_decisions_csv_matches_parser():
    committed = pd.read_csv(C.DATA / "mas_policy_decisions.csv", keep_default_na=False)
    assert len(committed) >= 63
    assert set(committed["stance"]) <= {"tighten", "ease", "unchanged", "mixed"}
    if (C.RAW / "mas_past_policy_decisions.html").exists():
        fresh = parse.load_decisions()
        assert committed["date"].tolist() == fresh["date"].astype(str).tolist()


def test_decisions_csv_round_trip(tmp_path):
    """The committed table reads back into exactly the parser's frame (used when the page isn't downloaded)."""
    df = parse.parse_decisions((FIX / "decisions_snippet.html").read_text())
    df.to_csv(tmp_path / "d.csv", index=False)
    back = parse.decisions_from_csv(tmp_path / "d.csv")
    pd.testing.assert_frame_equal(df.reset_index(drop=True), back, check_dtype=False)
    assert type(back["date"].iloc[0]) is type(df["date"].iloc[0])


def test_duplicate_and_invalid_weekly_observations_fail():
    row = {"date": "2026-11-20", "value": 142.05}
    for rows in [[row, row], [dict(row, value=-1)], [dict(row, date="2026-11-21")]]:
        with pytest.raises(ValueError):
            parse.parse_sneer({"elements": rows})
