r"""Daily tracker: S$NEER proxy between MAS's weekly prints, daily position in the ESTIMATED band, and an
event study around MAS decisions.

Daily proxy (see proxy.py): chain-linked to the latest MAS weekly print. Up to the last print the rolling
Phase 2 weights in force at the time are used; after it, the basket re-estimated on the latest 156 weeks.

Daily position: pos_d = (\ln \hat S_d - m_d) / (width_d / 2), with m_d the estimated mid-point on day d
(current policy assumed unchanged since the last MAS decision).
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
from . import proxy
from .band_report import BAND_FILL, HALF_WIDTH, WIDE_EXTRA
from .basket_report import INK, INK2, OUT_F, OUT_T, SERIES, _write, save

# Next statement: MAS advance release calendar, read 8 Dec 2026 ("Quarterly NLT 29 Jan 2027").
NEXT_MPS = {"date": "2027-01-29", "qualifier": "no later than", "source": "MAS advance release calendar"}
PROXY_SD = 0.0007   # proxy error vs MAS's print: ~ the RMSE under monthly releases (0.073%, tracker_proxy_check)
EVENT_WINDOW = (-10, 20)
EVENT_START = "2006-02-01"


def tracker_weights(ctx: dict, as_published: bool = False, monthly: bool = False) -> pd.DataFrame:
    """Rolling weights, plus the latest 156-week fit.

    Retrospective (default): each rolling fit applies from the first week it forecasts, and the latest fit
    from the day after the last MAS week. A fit's sample ends with the print for the week before, which MAS
    only posts later, so the retrospective series uses each fit before it could have been known.
    as_published=True simulates availability of the last training print: ten days after its week, or with the
    rest of its calendar month if monthly=True (proxy.release_dates)."""
    P = ctx["panel"]
    W = ctx["rolling_weights"].copy()
    latest = B.fit(P.iloc[-156:], "changes", ccys=list(W.columns)).weights
    if as_published:
        # a fit dated week k uses prints up to week k-1, so it counts from that print's release
        W.index = proxy.release_dates(P.index[P.index.get_indexer(W.index) - 1], monthly)
        W.loc[proxy.release_dates(P.index[-1:], monthly)[0]] = latest
    else:
        W.loc[P.index[-1] + pd.Timedelta(days=1)] = latest
    return W.sort_index()


def daily_frame(ctx: dict, seed: int = 5) -> pd.DataFrame:
    st, fit, draws = ctx["st"], ctx["fit"], ctx["draws"]
    d = proxy.daily_proxy(ctx["fx"], ctx["sneer"], tracker_weights(ctx))
    d = d[d.index > BD.START]
    dates = d.index
    mid = fit.mid(dates)
    hw = BD.half_width_path(st, dates, HALF_WIDTH, HALF_WIDTH + WIDE_EXTRA)
    out = pd.DataFrame({"proxy": np.exp(d["ln_proxy"]), "ln_proxy": d["ln_proxy"], "anchor_week": d["anchor_week"],
                        "mid_est": np.exp(mid), "upper_est": np.exp(mid + hw), "lower_est": np.exp(mid - hw),
                        "pos_est": BD.position(d["ln_proxy"].values, mid, hw),
                        "weights_backfilled": d["weights_backfilled"]}, index=dates)
    # uncertainty over the last ~13 months only (enough for the chart and summary)
    recent = dates[dates >= dates[-1] - pd.Timedelta(days=400)]
    mids, hws = BD.band_paths(fit, draws, recent, WIDE_EXTRA)
    rng = np.random.default_rng(seed)
    y = d.loc[recent, "ln_proxy"].values[None, :] + rng.normal(0, PROXY_SD, (len(mids), 1))
    q = np.nanquantile((y - mids) / hws, [0.10, 0.90], axis=0)
    out.loc[recent, "pos_est_p10"], out.loc[recent, "pos_est_p90"] = q[0], q[1]
    return out


SENS_DELTAS = (0.0045, 0.005, 0.006, 0.0065)   # alternative slope assumptions


def delta_sensitivity(ctx: dict, daily: pd.DataFrame, deltas=SENS_DELTAS) -> pd.DataFrame:
    """Latest pos_t and room to the band edges if the band is refitted with another step size delta.

    Agreement and the outside share are similar at 0.50–0.60pp. The 0.45pp stress case has 5.4% outside
    (band_delta_scan), so the choice of 0.50pp within that range is a convention, not an estimate.
    """
    d = daily.index[-1]
    ln = daily["ln_proxy"].iloc[-1]
    hw = BD.half_width_path(ctx["st"], [d], HALF_WIDTH, HALF_WIDTH + WIDE_EXTRA)[0]
    rows = []
    for delta in deltas:
        f = BD.fit_band(ctx["st"], ctx["wk"], delta)
        mid = f.mid([d])[0]
        rows.append({"delta_pp": 100 * delta, "slope_est_pct_pa": 100 * BD.slope_at(ctx["st"], f.theta, [d])[0],
                     "mid_est": np.exp(mid), "pos_est": (ln - mid) / hw,
                     "to_ceiling_pct_est": 100 * (mid + hw - ln), "to_floor_pct_est": 100 * (ln - mid + hw)})
    return pd.DataFrame(rows).set_index("delta_pp")


def summary_table(daily: pd.DataFrame, sneer: pd.Series, slope_pct: float,
                  sens: pd.DataFrame | None = None) -> pd.DataFrame:
    """Latest reading. Changes are over 7 and 30 calendar days (last observation on or before)."""
    last = daily.iloc[-1]
    d = daily.index[-1]

    def chg(days: int, col: str, pct: bool) -> float:
        ref = daily.loc[:d - pd.Timedelta(days=days)].iloc[-1]
        return 100 * (last["ln_proxy"] - ref["ln_proxy"]) if pct else last[col] - ref[col]

    rows = [
        ("Date of latest FX fix", f"{d:%d %b %Y}"),
        ("Last MAS weekly print", f"{sneer.iloc[-1]:.2f} (week ending {sneer.index[-1]:%d %b %Y})"),
        ("S$NEER proxy, latest", f"{last['proxy']:.2f}"),
        ("Change over 1 week / 1 month (7 / 30 calendar days)", f"{chg(7, '', True):+.2f}% / {chg(30, '', True):+.2f}%"),
        ("Estimated mid-point", f"{last['mid_est']:.2f}"),
        ("Position in band, pos_t (ESTIMATE)",
         f"{last['pos_est']:+.2f} (80% range {last['pos_est_p10']:+.2f} to {last['pos_est_p90']:+.2f})"),
        ("pos_t change over 1 week / 1 month (ESTIMATE)", f"{chg(7, 'pos_est', False):+.2f} / {chg(30, 'pos_est', False):+.2f}"),
        ("Distance to ceiling / floor (ESTIMATE)",
         f"{100 * np.log(last['upper_est'] / last['proxy']):.2f}% / {100 * np.log(last['proxy'] / last['lower_est']):.2f}%"),
        ("Slope of band (ESTIMATE)", f"{slope_pct:.2f}% p.a."),
    ]
    if sens is not None:
        lo, hi = sens.index.min(), sens.index.max()
        rows.append((f"pos_t at {lo:.2f}pp (stress) / {hi:.2f}pp (high step), estimated",
                     f"{sens.loc[lo, 'pos_est']:+.2f} / {sens.loc[hi, 'pos_est']:+.2f} "
                     f"(ceiling {sens.loc[lo, 'to_ceiling_pct_est']:.2f}% / {sens.loc[hi, 'to_ceiling_pct_est']:.2f}% away)"))
    if pd.Timestamp("2026-10-14") <= d < pd.Timestamp(NEXT_MPS["date"]):
        rows.append(("Next MAS statement", f"{NEXT_MPS['qualifier']} {pd.Timestamp(NEXT_MPS['date']):%d %b %Y} ({NEXT_MPS['source']})"))
    return pd.DataFrame(rows, columns=["", "value"]).set_index("")


def proxy_check(daily: pd.DataFrame, sneer: pd.Series, start: str = "2009",
                daily_lag2: pd.DataFrame | None = None, daily_vintage: pd.DataFrame | None = None,
                daily_monthly: pd.DataFrame | None = None) -> pd.DataFrame:
    r"""Out-of-sample check of the daily proxy: the Mon-Fri mean of the daily proxy in week w against MAS's
    print for w, in % of the index. `daily` is anchored on the print for w-1 (weights fixed before w);
    `daily_lag2`, if given, on the print for w-2, under the assumed lag; `daily_vintage` is
    the same with weights that count after a simulated ten-day publication lag; `daily_monthly` assumes MAS
    releases each calendar month of prints together, for both the anchor and the weights.
    This is a nowcast: weights come from earlier weeks, the exchange rates are those of week w itself."""
    def errors(d):
        # score only days whose weights were in force: back-filled days (before the first fit, or before the
        # first published fit in the vintage case) drop out, and a week left with < MIN_DAYS days is skipped
        ln = d.loc[~d["weights_backfilled"].astype(bool), "ln_proxy"]
        g = ln.groupby(ln.index.to_period("W-FRI").end_time.normalize()).agg(["mean", "size"])
        wk = g[g["size"] >= B.MIN_DAYS].join(np.log(sneer).rename("y"), how="inner").loc[start:]
        return 100 * (wk["mean"] - wk["y"])
    cases = [("anchored 1 week back", errors(daily))]
    if daily_lag2 is not None:
        cases.append(("anchored 2 weeks back (assumed lag)", errors(daily_lag2)))
    if daily_vintage is not None:
        cases.append(("anchored 2 weeks back, simulated vintage, ten-day lag", errors(daily_vintage)))
    if daily_monthly is not None:
        cases.append(("latest released print, simulated vintage, monthly releases", errors(daily_monthly)))
    rows = []
    for name, e in cases:
        for k, x in ((f"{start}-{e.index[-1]:%Y}", e), (f"2024-{e.index[-1]:%Y}", e.loc["2024":])):
            rows.append({"case": f"{name}, {k} ({len(x)} weeks)", "rmse_pct": np.sqrt((x ** 2).mean()),
                         "mae_pct": x.abs().mean(), "max_abs_pct": x.abs().max(), "bias_pct": x.mean()})
    return pd.DataFrame(rows).set_index("case")


# --- event study ---------------------------------------------------------------------------------
def event_study(fx: pd.DataFrame, dec: pd.DataFrame, W: pd.DataFrame,
                pos_daily: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    r"""Paths around each MAS decision, in business days relative to the decision (t = 0).

    The S$NEER move uses a fixed-weight basket index (weights in force before the decision), so the path
    has no re-anchoring jumps: 100 x [w'\ln e_{t} - w'\ln e_{-1}]. pos_t is the daily estimate; at a
    re-centring it jumps by construction.
    """
    loge = np.log(1.0 / fx[list(W.columns)]).dropna()
    dec = dec.copy()
    dec["date"] = pd.to_datetime(dec["date"])
    dec = dec[dec["date"] >= EVENT_START]
    lo, hi = EVENT_WINDOW
    paths, rows = [], []
    for _, r in dec.iterrows():
        D = r["date"]
        k0 = loge.index.searchsorted(D)            # first business day on/after the decision
        if k0 + lo < 0 or k0 + hi >= len(loge):
            continue
        w = proxy.weights_asof(W, pd.DatetimeIndex([D - pd.Timedelta(days=1)])).values[0]
        idx = loge.index[k0 + lo:k0 + hi + 1]
        basket = loge.loc[idx].values @ w
        move = 100 * (basket - basket[-lo - 1])    # relative to t = -1
        pos = pos_daily.reindex(idx).values
        kind = ("recentre" if r["centre_change"] != "none" else "slope" if r["slope_change"] != "none" else "hold")
        for h, (m, p) in enumerate(zip(move, pos), start=lo):
            paths.append({"date": D.date(), "stance": r["stance"], "kind": kind, "h": h, "move_pct": m, "pos": p})
        rows.append({"date": D.date(), "stance": r["stance"], "kind": kind, "off_cycle": r["off_cycle"],
                     "move_day0_pct": move[-lo], "move_to_t5_pct": move[-lo + 5], "move_to_t20_pct": move[-1],
                     "pos_est_t_minus1": pos[-lo - 1], "pos_est_t20": pos[-1]})
    return pd.DataFrame(paths), pd.DataFrame(rows).set_index("date")


# --- outputs ---------------------------------------------------------------------------------------
def run(ctx: dict | None = None) -> dict:
    from .band_report import build
    ctx = ctx or build()
    daily = daily_frame(ctx)
    C.PROCESSED.mkdir(parents=True, exist_ok=True)
    daily.to_csv(C.PROCESSED / "tracker_daily.csv", float_format="%.6f")
    slope = 100 * BD.slope_at(ctx["st"], ctx["fit"].theta, [daily.index[-1]])[0]
    sens = delta_sensitivity(ctx, daily)
    _write(sens, "tracker_delta_sensitivity", ".3f")
    tab = summary_table(daily, ctx["sneer"], slope, sens)
    if max(pd.to_datetime(ctx["dec"]["date"])) > pd.Timestamp("2026-10-14"):
        tab = tab.drop(index="Next MAS statement", errors="ignore")
    OUT_T.mkdir(parents=True, exist_ok=True)
    (OUT_T / "tracker_summary.md").write_text(tab.to_markdown() + "\n\nAll band quantities are ESTIMATES.\n")
    last = daily.iloc[-1]
    summary = {"date": f"{daily.index[-1]:%Y-%m-%d}", "proxy": float(last["proxy"]),
               "last_mas_print": round(float(ctx["sneer"].iloc[-1]), 3),
               "last_mas_week": f"{ctx['sneer'].index[-1]:%Y-%m-%d}",
               "mid_est": float(last["mid_est"]), "pos_est": round(float(last["pos_est"]), 3),
               "pos_est_p10": round(float(last["pos_est_p10"]), 3), "pos_est_p90": round(float(last["pos_est_p90"]), 3),
               "to_ceiling_pct_est": round(100 * float(np.log(last["upper_est"] / last["proxy"])), 3),
               "to_floor_pct_est": round(100 * float(np.log(last["proxy"] / last["lower_est"])), 3),
               "delta_sensitivity": {f"{k:.2f}pp": {c: float(v) for c, v in r.items()}
                                     for k, r in sens.iterrows()},
               "half_width_pct": round(100 * float(np.log(last["upper_est"] / last["mid_est"])), 8),
               "next_mps": NEXT_MPS if "Next MAS statement" in tab.index else None}
    (OUT_T / "tracker_summary.json").write_text(json.dumps(summary, indent=1) + "\n")

    from . import usdsgd
    usdsgd.run(float(ctx["fx"].loc[daily.index[-1], "USD"]), summary["date"],
               forward_to=(summary["next_mps"] or {}).get("date"), matched_fix=True)
    lag2 = proxy.daily_proxy(ctx["fx"], ctx["sneer"], tracker_weights(ctx), lag_weeks=2)
    vintage = proxy.daily_proxy(ctx["fx"], ctx["sneer"], tracker_weights(ctx, as_published=True), lag_weeks=2)
    monthly = proxy.daily_proxy(ctx["fx"], ctx["sneer"], tracker_weights(ctx, as_published=True, monthly=True),
                                monthly=True)
    _write(proxy_check(daily, ctx["sneer"], daily_lag2=lag2, daily_vintage=vintage, daily_monthly=monthly),
           "tracker_proxy_check", ".3f")
    paths, ev = event_study(ctx["fx"], ctx["dec"], tracker_weights(ctx), daily["pos_est"])
    _write(ev, "event_study_by_decision", ".2f")
    # Split by mechanism: a re-centring moves the band itself (an easing re-centred "at the prevailing level"
    # places the mid near the proxy), a slope change only tilts it.
    def by_stance(e: pd.DataFrame) -> pd.DataFrame:
        g = e.groupby(["stance", "kind"]).agg(n=("move_day0_pct", "size"), day0_mean=("move_day0_pct", "mean"),
                                              t5_mean=("move_to_t5_pct", "mean"), t20_mean=("move_to_t20_pct", "mean"),
                                              day0_median=("move_day0_pct", "median"))
        names = {"slope": "slope only", "recentre": "re-centring", "hold": "no change"}
        g.index = [f"{s}, {names[k]} (n={n})" if s != "unchanged" else f"unchanged (n={n})"
                   for (s, k), n in zip(g.index, g.pop("n"))]
        g.index.name = "stance, mechanism"
        return g
    grp = by_stance(ev)
    _write(grp, "event_study_by_stance", ".2f")
    # sensitivity: only decisions whose weights come from a rolling fit in force (from the first fit, 2 Jan 2009);
    # earlier decisions use back-filled weights estimated on later data
    first_fit = ctx["rolling_weights"].index[0]
    _write(by_stance(ev[pd.to_datetime(ev.index) >= first_fit]), "event_study_by_stance_from_2009", ".2f")
    _charts(daily, paths, ctx)
    return {"summary": tab["value"].to_dict(),
            "event_study_by_stance": grp.round(3).to_dict("index")}


def _charts(daily: pd.DataFrame, paths: pd.DataFrame, ctx: dict) -> None:
    OUT_F.mkdir(parents=True, exist_ok=True)
    x = daily.loc[daily.index[-1] - pd.Timedelta(days=365):]
    sneer = ctx["sneer"].loc[x.index[0]:]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 6.6), sharex=True, gridspec_kw={"height_ratios": [3, 2]})
    a1.fill_between(x.index, x["lower_est"], x["upper_est"], color=BAND_FILL, lw=0, label="Estimated band (±2%)")
    a1.plot(x.index, x["mid_est"], color=SERIES[0], lw=1.2, ls="--", label="Estimated mid-point")
    a1.plot(x.index, x["proxy"], color=INK, lw=1.3, label="Daily S$NEER proxy")
    a1.plot(sneer.index - pd.Timedelta(days=2), sneer.values, "o", ms=3.5, color=SERIES[1],
            label="MAS weekly print (plotted mid-week)")
    for D in pd.to_datetime(ctx["dec"]["date"]):
        if D >= x.index[0]:
            a1.axvline(D, color=INK2, lw=0.8, ls=":")
            a2.axvline(D, color=INK2, lw=0.8, ls=":")
    a1.set_ylabel("Index, Jan 1999 = 100")
    a1.legend(loc="lower right", fontsize=8, frameon=True, facecolor="white", edgecolor="#e6e6e6", framealpha=1)
    last = x.iloc[-1]
    a1.set_title(f"S$NEER tracker to {x.index[-1]:%d %b %Y}: proxy {last['proxy']:.2f}, "
                 f"pos_t {last['pos_est']:+.2f} (ESTIMATES; dotted lines = MAS decisions)", loc="left", color=INK)
    a2.fill_between(x.index, x["pos_est_p10"], x["pos_est_p90"], color="#84b9f3", lw=0, label="80% range")
    a2.plot(x.index, x["pos_est"], color=SERIES[0], lw=1.5, label="pos_t, central estimate")
    for v in (-1, 1):
        a2.axhline(v, color=INK2, lw=0.9, ls="--")
    a2.axhline(0, color=INK2, lw=0.6)
    a2.set_ylim(-1.3, 1.3)
    a2.set_ylabel("pos_t (ESTIMATE)")
    a2.legend(loc="lower left", fontsize=8, ncol=2)
    a2.xaxis.set_major_formatter(mdates.ConciseDateFormatter(a2.xaxis.get_major_locator()))
    fig.tight_layout()
    save(fig, "tracker_daily.png", daily.index[-1])
    plt.close(fig)

    order = [("tighten", SERIES[1], "Tightening"), ("ease", SERIES[2], "Easing"), ("unchanged", SERIES[0], "No change")]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4))
    for st_, col, lab in order:
        g = paths[paths["stance"] == st_].groupby("h")
        n = paths.loc[paths["stance"] == st_, "date"].nunique()
        a1.plot(g["move_pct"].mean().index, g["move_pct"].mean(), color=col, label=f"{lab} (n={n})")
        a2.plot(g["pos"].mean().index, g["pos"].mean(), color=col, label=f"{lab} (n={n})")
    for a in (a1, a2):
        a.axvline(0, color=INK2, lw=0.8, ls=":")
        a.set_xlabel("Business days relative to MAS decision")
    a1.axhline(0, color=INK2, lw=0.6)
    a1.set_ylabel("S$NEER basket change since t-1 (%)")
    a1.set_title("Average S$NEER move around decisions", loc="left", color=INK, fontsize=10)
    a2.set_ylabel("pos_t (ESTIMATE)")
    a2.set_title("Average position in band", loc="left", color=INK, fontsize=10)
    a1.legend(fontsize=8, loc="upper left")
    fig.suptitle(f"Event study, 2006-{max(paths.date).year} decisions (re-centrings move pos_t mechanically at t = 0)",
                 x=0.02, ha="left", color=INK, fontsize=10.5)
    fig.tight_layout()
    save(fig, "event_study.png", daily.index[-1])
    plt.close(fig)
