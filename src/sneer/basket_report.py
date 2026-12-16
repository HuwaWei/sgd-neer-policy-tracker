"""Phase 2 outputs: basket weights, fit statistics, currency selection, placebo and charts.

Run with `python -m sneer basket`. Writes output/tables/*.csv|.md, output/figures/*.png and
data/processed/basket_weights_latest.json (the basket used by the daily tracker).
"""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import basket as B
from . import config as C
from . import parse

OUT_T = C.ROOT / "output" / "tables"
OUT_F = C.ROOT / "output" / "figures"
WINDOW, STEP = 156, 13

# Chart styling: validated categorical order (blue, orange, aqua, yellow, magenta, green), recessive axes.
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True, "legend.frameon": False,
    "figure.dpi": 110, "savefig.dpi": 150, "savefig.bbox": "tight", "lines.linewidth": 2,
})


DISCLAIMER = ("Band and basket figures are ESTIMATES, not MAS data. Sources: MAS, New York Fed, SingStat. "
              "For information only; not investment advice.")


def save(fig, name: str, asof, y: float = -0.01) -> None:
    """Save a figure with an as-of date and the disclaimer in a footer (y in figure coordinates)."""
    fig.text(0.0, y, f"Data to {pd.Timestamp(asof):%d %b %Y}. {DISCLAIMER}", ha="left", va="top",
             fontsize=7, color=INK2, transform=fig.transFigure)
    fig.savefig(OUT_F / name)


def _write(df: pd.DataFrame, name: str, floatfmt: str = ".3f") -> None:
    OUT_T.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_T / f"{name}.csv", float_format="%.6f")
    show = df.reset_index()
    for col in show:
        if pd.api.types.is_float_dtype(show[col]):
            fmt = ".0f" if col.endswith("_n") or col in ("weeks", "oos_weeks") else floatfmt
            show[col] = show[col].map(lambda v: "—" if pd.isna(v) else format(v, fmt))
        elif pd.api.types.is_datetime64_any_dtype(show[col]):
            show[col] = show[col].dt.strftime("%Y-%m-%d")
    (OUT_T / f"{name}.md").write_text(show.to_markdown(index=False, disable_numparse=True) + "\n")


def drop_one(panel: pd.DataFrame) -> pd.DataFrame:
    """Out-of-sample cost of leaving each currency out of the change-based rolling basket."""
    base = B.oos_summary(B.rolling_oos(panel, "changes", WINDOW, STEP)[0])
    rows = []
    for c in B.BASKET:
        keep = [x for x in B.BASKET if x != c]
        s = B.oos_summary(B.rolling_oos(panel, "changes", WINDOW, STEP, ccys=keep)[0])
        rows.append({"dropped": c, "oos_r2_changes": s["oos_r2_changes"],
                     "delta_r2_bp": 1e4 * (s["oos_r2_changes"] - base["oos_r2_changes"]),
                     "h4_rmse_pct": s["h4_rmse_pct"],
                     "delta_h4_rmse_bp": 100 * (s["h4_rmse_pct"] - base["h4_rmse_pct"])})
    return pd.DataFrame(rows).set_index("dropped").sort_values("delta_r2_bp")


def run() -> dict:
    fx, sneer, trade = parse.load_fx_daily(), parse.load_sneer(), parse.load_trade_by_currency()
    P = B.weekly_panel(fx, sneer)
    tw = B.trade_weights(trade)
    f_lvl, f_chg = B.fit(P, "levels"), B.fit(P, "changes")

    preds, wts = {}, {}
    for mode in ("levels", "changes", "trade"):
        preds[mode], wts[mode] = B.rolling_oos(P, mode, WINDOW, STEP, tw=tw)
    latest = B.fit(P.iloc[-WINDOW:], "changes")  # production basket: last 3 years, weekly changes

    # --- weights table
    roll = wts["changes"]
    W = pd.DataFrame({
        "levels_full": f_lvl.weights, "changes_full": f_chg.weights,
        "changes_last156w": latest.weights,
        "rolling_min": roll.min(), "rolling_max": roll.max(),
        f"trade_{tw.index.max()}": tw.iloc[-1],
    }).loc[B.BASKET] * 100
    W = W.sort_values("changes_full", ascending=False)
    _write(W, "basket_weights", ".1f")

    # --- fit table
    tdy = B.trade_index_changes(P, tw)
    dy = P["y"].diff().iloc[1:]
    tdev = P["y"].iloc[1:] - (P["y"].iloc[0] + tdy.cumsum())
    is_lvl, is_chg = B.in_sample(P, f_lvl), B.in_sample(P, f_chg)
    fit_rows = {
        "In-sample, levels weights": {"r2_levels": is_lvl["r2_levels"], "r2_changes": is_lvl["r2_changes"],
                                      "rmse_pct": is_lvl["level_rmse_pct"], "max_abs_pct": is_lvl["level_max_abs_pct"],
                                      "durbin_watson": is_lvl["dw_levels"]},
        "In-sample, changes weights (cumulated)": {"r2_levels": is_chg["r2_levels"], "r2_changes": is_chg["r2_changes"],
                                                   "rmse_pct": is_chg["level_rmse_pct"],
                                                   "max_abs_pct": is_chg["level_max_abs_pct"],
                                                   "durbin_watson": is_chg["dw_levels"]},
        "Trade weights, prior year (cumulated, demeaned)": {
            "r2_levels": B.r2(P["y"].iloc[1:], P["y"].iloc[1:] - (tdev - tdev.mean())),
            "r2_changes": B.r2(dy, tdy), **{k: v for k, v in B.level_stats(tdev - tdev.mean()).items()
                                           if k in ("rmse_pct", "max_abs_pct")},
            "durbin_watson": B.durbin_watson((tdev - tdev.mean()).values)},
    }
    is_tab = pd.DataFrame(fit_rows).T
    _write(is_tab, "basket_fit_in_sample", ".4f")

    oos = pd.DataFrame({m: B.oos_summary(preds[m]) for m in preds}).T
    oos.index = ["Rolling 156w, levels", "Rolling 156w, changes", "Trade weights, prior year"]
    _write(oos, "basket_fit_oos", ".3f")
    every = B.every_origin_errors(P, wts["changes"])
    every.index = [f"{h} week{'s' if h > 1 else ''} ahead" for h in every.index]
    every.index.name = "Rolling 156w, changes: every week as anchor"
    _write(every, "basket_fit_oos_every_week", ".3f")

    # UOB-comparable statistic: in-sample levels fit on Jan 2018 - Dec 2020 only.
    Q = P.loc["2018-01":"2020-12"]
    uob = B.in_sample(Q, B.fit(Q, "levels"))

    sel = drop_one(P)
    _write(sel, "basket_drop_one", ".2f")

    pl = B.placebo_r2(P, n_sims=200)
    plq = pl.quantile([0.05, 0.5, 0.95]).T
    plq.columns = ["p05", "p50", "p95"]
    _write(plq, "basket_placebo", ".3f")

    # --- production basket for the daily tracker
    C.PROCESSED.mkdir(parents=True, exist_ok=True)
    (C.PROCESSED / "basket_weights_latest.json").write_text(json.dumps({
        "method": "simplex-constrained LS on weekly log changes, last 156 weeks",
        "estimated_through": str(P.index[-1].date()), "window_start": str(P.index[-WINDOW].date()),
        "convention": "e_i = units of currency i per SGD; weights sum to 1",
        "weights": {k: round(float(v), 6) for k, v in latest.weights.items()},
    }, indent=1))

    _charts(P, W, roll, preds, tw)

    summary = {
        "sample": f"{P.index[0].date()} to {P.index[-1].date()} ({len(P)} weeks)",
        "in_sample": is_tab.round(4).to_dict("index"),
        "oos": oos.round(4).to_dict("index"),
        "oos_every_week_changes": every.round(4).to_dict("index"),
        "uob_window_2018_2020": {k: round(v, 4) for k, v in uob.items()},
        "placebo": plq.round(3).to_dict("index"),
    }
    for row in summary["oos"].values():
        for key, value in row.items():
            if pd.isna(value):
                row[key] = None
    (OUT_T / "basket_summary.json").write_text(json.dumps(summary, indent=1, allow_nan=False) + "\n")
    return summary


def _charts(P, W, roll, preds, tw) -> None:
    OUT_F.mkdir(parents=True, exist_ok=True)

    # 1. Weights: statistical (levels, changes) vs trade
    tcol = [c for c in W.columns if c.startswith("trade_")][0]
    period = f"{P.index[0]:%Y}-{P.index[-1]:%y}"
    cols = [("levels_full", f"Levels fit, {period}"), ("changes_full", f"Weekly-changes fit, {period}"),
            (tcol, f"Trade weights, {tw.index.max() - 1} goods trade")]
    fig, ax = plt.subplots(figsize=(8, 5.2))
    y = np.arange(len(W))
    h = 0.26
    for j, (c, lab) in enumerate(cols):
        ax.barh(y + (j - 1) * h, W[c], height=h - 0.03, color=SERIES[j], label=lab)
    ax.set_yticks(y, W.index)
    ax.invert_yaxis()
    ax.set_xlabel("Weight in basket (%)")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right")
    ax.set_title("Estimated S$NEER basket weights vs trade weights (ESTIMATES)", loc="left", color=INK)
    save(fig, "basket_weights.png", P.index[-1])
    plt.close(fig)

    # 2. Rolling weights (change-based, 156-week window)
    top = W.index[:6]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for j, c in enumerate(top):
        ax.plot(roll.index, 100 * roll[c], color=SERIES[j], label=c)
    ax.set_ylabel("Weight (%)")
    ax.legend(ncol=6, loc="upper left", bbox_to_anchor=(0, -0.08))
    ax.set_title("Rolling basket weights: 156-week window, re-estimated every 13 weeks (ESTIMATES)",
                 loc="left", color=INK)
    save(fig, "basket_rolling_weights.png", P.index[-1], y=-0.065)
    plt.close(fig)

    # 3. Out-of-sample tracking error (anchored on the last MAS print before each 13-week block)
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for j, (m, lab) in enumerate([("changes", "Rolling change-based basket"),
                                  ("trade", "Prior-year trade-weight basket")]):
        d = 100 * preds[m]["dev_anchored"]
        ax.plot(d.index, d, color=SERIES[j], lw=1.2 if m == "changes" else 1.0, label=lab,
                zorder=3 if m == "changes" else 2)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_ylabel("Actual minus proxy (%)")
    ax.legend(loc="upper left", frameon=True, facecolor="white", framealpha=0.95)
    ax.set_title("Out-of-sample S$NEER tracking error, 1-13 weeks after each re-estimation",
                 loc="left", color=INK)
    save(fig, "basket_tracking_oos.png", P.index[-1])
    plt.close(fig)
