r"""The estimated policy band in USD/SGD terms.

MAS manages the trade-weighted S$NEER, not USD/SGD, so a band edge has no fixed USD/SGD level. This module
gives the USD/SGD level at which the S$NEER would sit at the estimated floor, mid-point and ceiling **if every
other currency in the basket stayed where it is against the US dollar**. Under that assumption the S\$ moves by
the same percentage against every basket currency, so the S$NEER and S\$/USD move one for one:

$$\ln \mathrm{USDSGD}_{edge} = \ln \mathrm{USDSGD}_d - (\ln B_{edge,d} - \ln \hat S_d).$$

A rise in the S$NEER is a stronger S\$, so the ceiling maps to the **lowest** USD/SGD level and the floor to the
highest. The mapping breaks when the US dollar itself moves. If the US dollar moves by x% against every other
basket currency while the S\$ holds its value against them, USD/SGD moves by x% but the S$NEER moves by only
minus the USD weight times x (about -0.235x at the 23.5% USD weight in the latest 156-week basket), and the levels
below shift. They are a reading at one set of cross rates, not levels MAS defends. Every figure is an
ESTIMATE, because the band itself is.

Inputs are the tracker's own summary (``output/tables/tracker_summary.json``), a USD/SGD rate, and optionally
the basket's move since the summary date, so the reading can be rolled forward a few days without MAS's
daily fixes. The band's mid-point drifts at the estimated slope over those days.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

from . import config as C

HALF_WIDTH_PCT = 2.0
SUMMARY = C.ROOT / "output/tables/tracker_summary.json"


def _check_positive(**values: float) -> None:
    for name, v in values.items():
        if not (isinstance(v, (int, float)) and math.isfinite(v) and v > 0):
            raise ValueError(f"{name} must be a positive, finite number (got {v!r})")


def roll_forward(proxy: float, mid: float, slope_pct_pa: float, days: int, basket_move_pct: float = 0.0):
    """Proxy and mid-point ``days`` calendar days after the summary date.

    The proxy moves by the basket's log move; the mid-point drifts at the band slope."""
    p = proxy * math.exp(basket_move_pct / 100)
    m = mid * math.exp(slope_pct_pa / 100 * days / 365.25)
    return p, m


def band_levels(proxy: float, mid: float, usdsgd: float, half_width_pct: float = HALF_WIDTH_PCT) -> dict:
    """S$NEER band edges and the USD/SGD level that puts the S$NEER at each, other crosses fixed."""
    _check_positive(proxy=proxy, mid=mid, usdsgd=usdsgd, half_width_pct=half_width_pct)
    hw = half_width_pct / 100
    ln_p = math.log(proxy)
    out = {}
    for name, k in (("ceiling", 1), ("mid", 0), ("floor", -1)):
        ln_b = math.log(mid) + k * hw
        out[name] = {
            "sneer_est": round(math.exp(ln_b), 3),
            "distance_pct_est": round(100 * (ln_b - ln_p), 3),       # + = S$ must strengthen to get there
            "usdsgd_est": round(usdsgd * math.exp(-(ln_b - ln_p)), 4),
        }
    out["pos_est"] = round((ln_p - math.log(mid)) / hw, 3)
    return out


def translate(summary: dict, usdsgd: float, asof: str, basket_move_pct: float = 0.0,
              forward_to: str | None = None) -> dict:
    """Band in USD/SGD terms on ``asof`` for every step size in the tracker's sensitivity table.

    ``basket_move_pct`` is the basket's log move (in %) from the summary date to ``asof``. If ``forward_to``
    is given, the edges are also projected to that date at today's cross rates (the slope moves them; the
    S$NEER is held where it is)."""
    _check_positive(usdsgd=usdsgd)
    if not math.isfinite(basket_move_pct):
        raise ValueError("basket_move_pct must be finite")
    d0 = pd.Timestamp(summary["date"])
    d1 = pd.Timestamp(asof)
    dates = [d0, d1] + ([pd.Timestamp(forward_to)] if forward_to is not None else [])
    if any(pd.isna(d) or d.tz is not None or d != d.normalize() for d in dates):
        raise ValueError("Expected calendar dates")
    hw = summary.get("half_width_pct", HALF_WIDTH_PCT)
    days = (d1 - d0).days
    if days < 0:
        raise ValueError("asof is before the tracker summary date")
    if days == 0 and basket_move_pct != 0:
        raise ValueError("basket_move_pct must be 0 when asof is the summary date")
    if forward_to is not None and pd.Timestamp(forward_to) < d1:
        raise ValueError("forward_to is before asof")
    out = {"summary_date": summary["date"], "asof": asof, "usdsgd": usdsgd,
           "basket_move_since_summary_pct": basket_move_pct, "by_step_size": {}}
    for step, s in summary["delta_sensitivity"].items():
        proxy, mid = roll_forward(summary["proxy"], s["mid_est"], s["slope_est_pct_pa"], days, basket_move_pct)
        row = {"slope_est_pct_pa": s["slope_est_pct_pa"], "proxy_est": round(proxy, 3), **band_levels(proxy, mid, usdsgd, hw)}
        if forward_to:
            fdays = (pd.Timestamp(forward_to) - d1).days
            _, mid_f = roll_forward(proxy, mid, s["slope_est_pct_pa"], fdays)
            f = band_levels(proxy, mid_f, usdsgd, hw)
            row["at_" + forward_to] = {k: f[k]["usdsgd_est"] for k in ("ceiling", "mid", "floor")}
        out["by_step_size"][step] = row
    return out


def table_md(res: dict) -> str:
    """Markdown table: one row per step size, USD/SGD at ceiling / mid / floor."""
    source = f"USD/SGD {res['usdsgd']:.5f}" if "usdsgd" in res else "matched MAS noon fix"
    lines = [f"Band in USD/SGD terms on {res['asof']} ({source}, other currencies held "
             "against USD; ESTIMATE)", "",
             "Step sizes are assumptions. The reference case is 0.50pp. The supplied basket move is "
             f"{res['basket_move_since_summary_pct']:+.3f}% from {res['summary_date']}.", "",
             "| Step size | Slope | S$NEER proxy | pos | USD/SGD at ceiling | at mid | at floor |",
             "|---|---|---|---|---|---|---|"]
    for step, r in res["by_step_size"].items():
        lines.append(f"| {step} | {r['slope_est_pct_pa']:.3f}% | {r['proxy_est']:.2f} | {r['pos_est']:+.2f} | "
                     f"{r['ceiling']['usdsgd_est']:.4f} ({r['ceiling']['distance_pct_est']:+.2f}%) | "
                     f"{r['mid']['usdsgd_est']:.4f} | {r['floor']['usdsgd_est']:.4f} "
                     f"({r['floor']['distance_pct_est']:+.2f}%) |")
    return "\n".join(lines) + "\n"


def run(usdsgd: float, asof: str, basket_move_pct: float = 0.0, forward_to: str | None = None,
        summary_path: Path = SUMMARY, matched_fix: bool = False) -> dict:
    summary = json.loads(Path(summary_path).read_text())
    res = translate(summary, usdsgd, asof, basket_move_pct, forward_to)
    if matched_fix:
        res.pop("usdsgd")
        res["source"] = "MAS noon USD/SGD fix on the proxy date"
    out_t = C.ROOT / "output/tables"
    (out_t / "band_usdsgd.json").write_text(json.dumps(res, indent=1) + "\n")
    (out_t / "band_usdsgd.md").write_text(table_md(res))
    return res


def basket_contributions(weights_pct: pd.Series, start: pd.Series, end: pd.Series) -> pd.Series:
    """Return log-move contributions in percentage points from currency units per USD.

    Each quote series must include SGD per USD, USD=1 and all the basket currencies.
    Weights are percentages from the dated changes_last156w column.
    """
    if (not weights_pct.index.is_unique or "SGD" in weights_pct or "USD" not in weights_pct
            or not math.isclose(weights_pct.sum(), 100, abs_tol=1e-4)
            or not all(math.isfinite(x) and x >= 0 for x in weights_pct)):
        raise ValueError("Expected unique, nonnegative basket weights summing to 100%")
    needed = [*weights_pct.index, "SGD"]
    def log_cross(q):
        if not q.index.is_unique or any(c not in q for c in needed) or q["USD"] != 1:
            raise ValueError("Provide every currency in units per USD, with USD=1")
        if not all(math.isfinite(q[c]) and q[c] > 0 for c in needed):
            raise ValueError("Quotes must be positive and finite")
        return (q.loc[weights_pct.index] / q["SGD"]).map(math.log)

    return (weights_pct * (log_cross(end) - log_cross(start))).rename("contribution_pct")
