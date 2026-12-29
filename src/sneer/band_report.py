"""Phase 3 outputs: estimated policy band, position in band with uncertainty, checks and charts.

Run with `python -m sneer band`. Every band parameter written here is an ESTIMATE.
"""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import band as BD
from . import basket as B
from . import config as C
from . import parse, proxy
from .basket_report import INK, INK2, OUT_F, OUT_T, SERIES, _write, save

DELTA = 0.005                 # "slightly" = 0.50 pp of annual slope (market convention, checked below)
DELTA_RANGE = (0.0045, 0.0065)
HALF_WIDTH = 0.02             # base band +/-2% (commonly cited; checked against the envelope below)
WIDE_EXTRA = 0.005            # "widen slightly" (Oct 2010 - Apr 2012) taken as +0.5 pp per side: assumption
N_DRAWS = 1000
BAND_FILL = "#cce3fd"         # light step of the blue ramp


def build() -> dict:
    """Everything the band and the daily tracker need. The policy structure is extended to the latest
    FX date, assuming no policy change since the last MAS decision."""
    fx, sneer, dec = parse.load_fx_daily(), parse.load_sneer(), parse.load_decisions()
    P = B.weekly_panel(fx, sneer)
    if len(P) < 157 or not (P.index.to_series().diff().dropna() == pd.Timedelta(days=7)).all():
        raise ValueError("Incomplete weekly panel. Check cached FX and MAS prints.")
    if P.index[-1] != sneer.index[-1]:
        raise ValueError("FX fixes do not cover the last S$NEER week. Refresh the FX files.")
    age = (fx.index[-1] - sneer.index[-1]).days
    if age > C.MAX_PRINT_AGE_DAYS:     # MAS releases a month of weekly prints together, so several weeks is normal
        raise ValueError(f"The last S$NEER print is {age} days older than the last FX fix "
                         f"(limit {C.MAX_PRINT_AGE_DAYS}). Refresh the S$NEER feed.")
    _, W = B.rolling_oos(P, "changes")
    daily = proxy.daily_proxy(fx, sneer, W)
    end = max(sneer.index[-1], fx.index[-1])
    st = BD.set_anchor_levels(BD.build_structure(dec, end), sneer, daily)
    wk = BD.weekly_frame(sneer, dec)
    fit = BD.fit_band(st, wk, DELTA)
    draws = BD.bootstrap(fit, wk, n=N_DRAWS, delta_range=DELTA_RANGE,
                         hw_range=(HALF_WIDTH - 0.005, HALF_WIDTH + 0.005))
    return {"fx": fx, "sneer": sneer, "dec": dec, "panel": P, "rolling_weights": W, "daily": daily,
            "st": st, "wk": wk, "fit": fit, "draws": draws}


def run(ctx: dict | None = None) -> dict:
    ctx = ctx or build()
    sneer, dec, st, wk, fit, draws = (ctx[k] for k in ("sneer", "dec", "st", "wk", "fit", "draws"))
    labels = pd.read_csv(C.DATA / "mas_band_position_statements.csv", keep_default_na=False)
    fit_free = BD.fit_band(st, wk, None)
    t = wk["t"]
    mid = fit.mid(t)
    hw = BD.half_width_path(st, t, HALF_WIDTH, HALF_WIDTH + WIDE_EXTRA)
    pos = pd.Series(BD.position(wk["y"].values, mid, hw), index=wk.index)

    # --- uncertainty
    mids, hws = BD.band_paths(fit, draws, t, WIDE_EXTRA)
    pos_draws = (wk["y"].values[None, :] - mids) / hws
    q = np.nanquantile(pos_draws, [0.025, 0.10, 0.5, 0.90, 0.975], axis=0)

    weekly = pd.DataFrame({
        "sneer": np.exp(wk["y"]), "mid_est": np.exp(mid), "upper_est": np.exp(mid + hw),
        "lower_est": np.exp(mid - hw), "half_width_est": hw, "pos_est": pos,
        "pos_est_p025": q[0], "pos_est_p10": q[1], "pos_est_p50": q[2], "pos_est_p90": q[3], "pos_est_p975": q[4],
        "decision_week": wk["decision_week"],
    }, index=wk.index)
    C.PROCESSED.mkdir(parents=True, exist_ok=True)
    weekly.to_csv(C.PROCESSED / "band_weekly.csv", float_format="%.6f")

    # --- tables
    slopes = []
    for s_, e_, c in st.slope_regimes:
        if e_ <= BD.START or s_ > sneer.index[-1]:
            continue
        d = dec[pd.to_datetime(dec["date"]) == s_]
        draws_g = 100 * draws["theta"] @ c
        slopes.append({"from": s_.date(), "to": min(e_, sneer.index[-1]).date(),
                       "mas_slope_wording": d["mas_slope_text"].iloc[0] if len(d) else "",
                       "slope_est_pct_pa": 100 * c @ fit.theta,
                       "slope_est_p10": np.quantile(draws_g, 0.10), "slope_est_p90": np.quantile(draws_g, 0.90),
                       "slope_est_free_delta": 100 * c @ fit_free.theta})
    slopes = pd.DataFrame(slopes).set_index("from")
    _write(slopes, "band_slopes", ".2f")

    anchors = pd.DataFrame([{"date": a["date"].date(), "mas_centre_wording": a["kind"],
                             "anchor_source": a.get("source", "direction-constrained fit"),
                             "mid_index_est": np.exp(a["level"]) if a["level"] is not None
                             else np.exp(fit.theta[st.params.index(a["free_param"])])}
                            for a in st.anchors]).set_index("date")
    _write(anchors, "band_anchors", ".2f")

    scan = []
    for d in [None, 0.003, 0.004, 0.0045, 0.005, 0.0055, 0.006, 0.0065, 0.007, 0.008]:
        f = BD.fit_band(st, wk, d)
        p = pd.Series(BD.position(wk["y"].values, f.mid(t), hw), index=wk.index)
        sc = BD.score_statements(p, labels, dec, wk)
        scan.append({"delta_pp": 100 * f.theta[0], "free_ls": d is None,
                     "mas_wording_agree": f"{int(sc['agree'].sum())}/{len(sc)}",
                     "weeks_outside_band_pct": 100 * (p[f.fit_mask].abs() > 1).mean(),
                     "latest_pos_est": p.iloc[-1]})
    scan = pd.DataFrame(scan).set_index("delta_pp")
    _write(scan, "band_delta_scan", ".2f")

    dev = 100 * pd.Series(wk["y"].values - mid, index=wk.index)[fit.fit_mask]
    is_wide = pd.Series(hw > HALF_WIDTH + 1e-9, index=wk.index)[fit.fit_mask]
    env = pd.DataFrame({
        k: {"weeks": len(x), "min": x.min(), "p01": x.quantile(0.01), "p05": x.quantile(0.05),
            "p95": x.quantile(0.95), "p99": x.quantile(0.99), "max": x.max(),
            "share_outside_2pct_est": 100 * (x.abs() > 2).mean()}
        for k, x in (("base band", dev[~is_wide]), ("wide band, Oct 2010-Apr 2012", dev[is_wide]))}).T
    env.index.name = "deviation_from_mid_est_pct"
    _write(env, "band_width_envelope", ".2f")

    checks = BD.score_statements(pos, labels, dec, wk)
    _write(checks.set_index("date"), "band_mas_wording_check", ".2f")

    last = weekly.iloc[-1]
    g_now = 100 * BD.slope_at(st, fit.theta, [sneer.index[-1]])[0]
    latest = {
        "week_ending": str(weekly.index[-1].date()),
        "sneer": round(float(last["sneer"]), 2),
        "mid_est": round(float(last["mid_est"]), 2),
        "deviation_from_mid_pct_est": round(float(100 * np.log(last["sneer"] / last["mid_est"])), 2),
        "pos_est": round(float(last["pos_est"]), 2),
        "pos_est_80pct": [round(float(last["pos_est_p10"]), 2), round(float(last["pos_est_p90"]), 2)],
        "pos_est_95pct": [round(float(last["pos_est_p025"]), 2), round(float(last["pos_est_p975"]), 2)],
        "to_ceiling_pct_est": round(float(100 * np.log(last["upper_est"] / last["sneer"])), 2),
        "to_floor_pct_est": round(float(100 * np.log(last["sneer"] / last["lower_est"])), 2),
        "slope_now_pct_pa_est": round(g_now, 2),
        "half_width_pct_assumed": 100 * HALF_WIDTH,
    }

    # --- model for the daily tracker
    model = {
        "note": "All band parameters are ESTIMATES.",
        "params": st.params, "theta": fit.theta.tolist(), "delta": DELTA, "half_width": HALF_WIDTH,
        "wide_extra": WIDE_EXTRA,
        "anchors": [{"date": str(a["date"].date()), "level": a["level"], "kind": a["kind"],
                     "source": a.get("source", "")} for a in st.anchors],
    }
    (C.PROCESSED / "band_model.json").write_text(json.dumps(model, indent=1))
    np.savez_compressed(C.PROCESSED / "band_draws.npz", theta=draws["theta"], half_width=draws["half_width"],
                        levels=np.array([[np.nan if v is None else v for v in lv] for lv in draws["levels"]]))

    _charts(weekly, dec)

    summary = {
        "delta_pp_used": 100 * DELTA, "delta_pp_free_ls": round(100 * fit_free.theta[0], 3),
        "statements_agree": f"{int(checks['agree'].sum())}/{len(checks)}",
        "labels_supported_by_mas_text": f"{int(checks['text_supports_label'].sum())}/{len(checks)}",
        "labels_not_supported": [f"{r.date} {r.kind} {r.mas_label}" for r in
                                 checks[~checks["text_supports_label"]].itertuples()],
        "weeks_outside_band_pct": round(float(100 * (pos[fit.fit_mask].abs() > 1).mean()), 2),
        "latest": latest,
    }
    (OUT_T / "band_summary.json").write_text(json.dumps(summary, indent=1))
    (OUT_T / "band_latest.md").write_text(pd.Series(latest).to_frame("value").to_markdown() + "\n")
    return summary


EPISODES = [
    ("GFC: slope to 0% (Oct 2008), re-centre down (Apr 2009)", "2007-07-01", "2010-07-31"),
    ("2015-16: slope cut Jan and Oct 2015, 0% from Apr 2016", "2014-07-01", "2016-12-31"),
    ("2020: slope 0% and re-centre down (30 Mar)", "2019-07-01", "2021-06-30"),
    ("2021-22: five tightenings, two off-cycle", "2021-07-01", "2023-06-30"),
    ("2025: two slight easings", "2024-07-01", "2025-12-31"),
    ("2026: two tightenings, then hold", "2025-10-01", "2026-12-31"),
]


def _band_axes(ax, w: pd.DataFrame, dec: pd.DataFrame, lo, hi, show_legend=False):
    x = w.loc[lo:hi]
    ax.fill_between(x.index, x["lower_est"], x["upper_est"], color=BAND_FILL, lw=0, label="Estimated band (±2%, wider Oct 2010–Apr 2012)")
    ax.plot(x.index, x["mid_est"], color=SERIES[0], lw=1.2, ls="--", label="Estimated mid-point")
    ax.plot(x.index, x["sneer"], color=INK, lw=1.6, label="S$NEER (MAS, weekly average)")
    for _, r in dec.iterrows():
        d = pd.Timestamp(r["date"])
        if pd.Timestamp(lo) <= d <= pd.Timestamp(hi) and r["stance"] != "unchanged":
            col = SERIES[1] if r["stance"] == "tighten" else SERIES[2]
            ax.axvline(d, color=col, lw=1.2, ls=":" if r["off_cycle"] else "-", alpha=0.9)
    if show_legend:
        ax.legend(loc="upper left", fontsize=8, frameon=True, facecolor="white", framealpha=0.96)


def _charts(w: pd.DataFrame, dec: pd.DataFrame) -> None:
    OUT_F.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    _band_axes(ax, w, dec, w.index[0], w.index[-1], show_legend=True)
    ax.set_ylabel("Index, Jan 1999 = 100")
    ax.set_title(f"S$NEER and its ESTIMATED policy band, 2002-{w.index[-1]:%Y} (orange: tightening, green: easing)",
                 loc="left", color=INK)
    save(fig, "band_history.png", w.index[-1])
    plt.close(fig)

    fig, axes = plt.subplots(3, 2, figsize=(10, 10.5))
    for ax, (title, lo, hi) in zip(axes.flat, EPISODES):
        _band_axes(ax, w, dec, lo, hi)
        ax.set_title(title, loc="left", fontsize=9.5, color=INK)
        ax.xaxis.set_major_locator(mdates.AutoDateLocator())
        ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(ax.xaxis.get_major_locator()))
    handles, labs = axes.flat[0].get_legend_handles_labels()
    fig.suptitle("Key episodes: S$NEER vs ESTIMATED band (vertical lines: MAS decisions, orange tighten, "
                 "green ease, dotted off-cycle)", x=0.02, ha="left", color=INK, fontsize=10.5)
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    fig.legend(handles, labs, loc="lower center", bbox_to_anchor=(0.5, 0.0), ncol=3, fontsize=8.5)
    save(fig, "band_episodes.png", w.index[-1], y=-0.012)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4.2))
    x = w.loc["2012":]
    ax.fill_between(x.index, x["pos_est_p025"], x["pos_est_p975"], color=BAND_FILL, lw=0, label="95% range")
    ax.fill_between(x.index, x["pos_est_p10"], x["pos_est_p90"], color="#84b9f3", lw=0, label="80% range")
    ax.plot(x.index, x["pos_est"], color=SERIES[0], lw=1.6, label="Central estimate")
    for v in (-1, 1):
        ax.axhline(v, color=INK2, lw=0.9, ls="--")
    ax.axhline(0, color=INK2, lw=0.6)
    ax.text(x.index[-1], 1.03, "ceiling", color=INK2, fontsize=8, va="bottom", ha="right", backgroundcolor="white")
    ax.text(x.index[-1], -1.03, "floor", color=INK2, fontsize=8, va="top", ha="right")
    ax.set_ylabel("pos_t (-1 floor, +1 ceiling)")
    ax.legend(loc="lower left", ncol=3, fontsize=8)
    ax.set_title("ESTIMATED position of the S$NEER in the policy band, with uncertainty", loc="left", color=INK)
    save(fig, "band_position.png", w.index[-1])
    plt.close(fig)
