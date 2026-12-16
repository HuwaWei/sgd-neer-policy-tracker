r"""Rates link (Phase 5): SGD money-market rates against the ESTIMATED band slope and position.

Under an exchange-rate-centred policy, SGD short rates are not set by MAS; uncovered interest parity ties them
to foreign rates and to the expected path of the S$NEER:

    i_SGD = i_foreign - E[appreciation of S$NEER] + risk premium,

and if the S$NEER is expected to follow the band mid-point, E[appreciation] is roughly the slope g.
Covered interest parity turns the same rate gap into FX swap points:  F / S = (1 + r_SGD tau) / (1 + r_USD tau'),
with S and F in S$ per US$.

Data: daily SORA (MAS), EFFR and SOFR (New York Fed), US$/S$ swap points (MAS, latest fixes only).
"""
from __future__ import annotations

import csv
import io
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import band as BD
from . import config as C
from .basket_report import INK, INK2, OUT_F, OUT_T, SERIES, _write, save
from .parse import _MONTHS

START = "2006-01"            # same start as the event study; SORA starts Jul 2005
TENOR_DAYS = 91              # 3-month swap: assumed day count from spot to the 3M date
NW_LAGS = 12                 # Newey-West lags (months)


# --- parsing -------------------------------------------------------------------------------------
def parse_sora_csv(text: str) -> pd.Series:
    """MAS 'Domestic Interest Rates (Daily)' CSV with the SORA column -> % p.a. by SORA value date."""
    rows = list(csv.reader(io.StringIO(text)))
    h = next(i for i, r in enumerate(rows) if r and r[0].startswith("SORA Value Date"))
    col = rows[h].index("SORA")
    year = month = None
    out = {}
    for r in rows[h + 1:]:
        if len(r) <= col or not r[2].strip().isdigit():
            continue
        year = int(r[0]) if r[0].strip() else year
        month = _MONTHS[r[1].strip()] if r[1].strip() else month
        v = r[col].strip()
        if v and v != "-":
            date = pd.Timestamp(year, month, int(r[2]))
            if date in out:
                raise ValueError("Duplicate SORA date")
            out[date] = float(v)
    return pd.Series(out, name="sora").sort_index()


def load_sora() -> pd.Series:
    files = sorted(C.RAW.glob("mas_rates_daily_*.csv"))
    if not files:
        raise FileNotFoundError("No MAS rates files in data/raw; run `python -m sneer download`")
    s = pd.concat([parse_sora_csv(f.read_text(encoding="utf-8-sig")) for f in files]).sort_index()
    if s.index.duplicated().any():
        raise ValueError("Duplicate SORA dates across files")
    return s


def load_nyfed(rate: str) -> pd.Series:
    d = json.loads((C.RAW / f"nyfed_{rate}.json").read_text())["refRates"]
    s = pd.Series({pd.Timestamp(x["effectiveDate"]): float(x["percentRate"]) for x in d}, name=rate)
    if len(s) != len(d):
        raise ValueError("Duplicate New York Fed date")
    return s.sort_index()


def load_swap_points() -> pd.DataFrame:
    df = pd.read_csv(C.RAW / "mas_swap_points_archive.csv", parse_dates=["date"]).set_index("date")
    if df.index.has_duplicates:
        raise ValueError("Duplicate swap dates")
    return df[["month1", "month3", "month6"]].sort_index()


# --- CIP -----------------------------------------------------------------------------------------
def cip_implied_sgd(spot: pd.Series, points: pd.Series, r_usd: pd.Series, days: int = TENOR_DAYS) -> pd.Series:
    r"""Implied SGD rate (% p.a., Act/365) from US$/S$ swap points (pips, S$ per US$ x 1e4) and a USD rate
    (% p.a., Act/360):  r_SGD = [ (F/S) (1 + r_USD d/360) - 1 ] 365/d,  F = S + points/10^4."""
    f_over_s = 1 + points / 1e4 / spot
    return 100 * (f_over_s * (1 + r_usd / 100 * days / 360) - 1) * 365 / days


def cip_check(fx: pd.DataFrame, sora: pd.Series, sofr: pd.Series) -> pd.DataFrame:
    if not (C.RAW / "mas_swap_points_archive.csv").exists():
        if fx.index[-1] != pd.Timestamp("2026-12-08"):
            raise FileNotFoundError("No current swap fixes. Run make download.")
        # The original ten fixes have rolled off the live feed. Preserve only derived estimates.
        df = pd.read_csv(C.DATA / "cip_estimates_2026-12-04.csv", parse_dates=["date"]).set_index("date")
        df["sofr"], df["sora"] = sofr.reindex(df.index), sora.reindex(df.index)
        df["implied_gap_3m"] = df["implied_sgd_3m"] - df["sofr"]
        df["sora_minus_sofr"] = df["sora"] - df["sofr"]
        return df[["sofr", "sora", "implied_sgd_3m", "implied_gap_3m", "sora_minus_sofr"]]
    sw = load_swap_points()
    df = pd.DataFrame({"usd_sgd_spot": fx["USD"].reindex(sw.index), "points_3m": sw["month3"],
                       "sofr": sofr.reindex(sw.index), "sora": sora.reindex(sw.index)})
    df["implied_sgd_3m"] = cip_implied_sgd(df["usd_sgd_spot"], df["points_3m"], df["sofr"])
    df["implied_gap_3m"] = df["implied_sgd_3m"] - df["sofr"]
    df["sora_minus_sofr"] = df["sora"] - df["sofr"]
    return df.drop(columns=["usd_sgd_spot", "points_3m"]).round(6)


# --- regression ----------------------------------------------------------------------------------
def ols_hac(y: np.ndarray, X: np.ndarray, lags: int, dates=None) -> tuple[np.ndarray, np.ndarray, float]:
    """OLS with Newey-West (Bartlett) standard errors. X must include the constant. Returns (b, se, R^2)."""
    XtX_inv = np.linalg.inv(X.T @ X)
    b = XtX_inv @ X.T @ y
    u = y - X @ b
    g = X * u[:, None]
    if dates is not None:
        # A lag is a calendar month. Excluded observations contribute zero score.
        months = pd.DatetimeIndex(dates).to_period("M")
        if months.has_duplicates or not months.is_monotonic_increasing:
            raise ValueError("Expected unique ordered months")
        g = pd.DataFrame(g, index=months).reindex(
            pd.period_range(months[0], months[-1], freq="M"), fill_value=0).to_numpy()
    S = g.T @ g
    for L in range(1, lags + 1):
        w = 1 - L / (lags + 1)
        G = g[L:].T @ g[:-L]
        S += w * (G + G.T)
    V = XtX_inv @ S @ XtX_inv
    r2 = 1 - (u ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return b, np.sqrt(np.diag(V)), r2


def monthly_frame(ctx: dict, sora: pd.Series, effr: pd.Series, band_weekly: pd.DataFrame) -> pd.DataFrame:
    """Monthly averages: SORA, EFFR, their gap, estimated slope (% p.a.) and estimated pos (MAS weekly prints)."""
    m = pd.DataFrame({"sora": sora.resample("ME").mean(), "effr": effr.resample("ME").mean()})
    days = pd.date_range(m.index[0] - pd.offsets.MonthBegin(1), m.index[-1], freq="D")
    slope = pd.Series(100 * BD.slope_at(ctx["st"], ctx["fit"].theta, days), index=days)
    m["slope_est"] = slope.resample("ME").mean()
    m["pos_est"] = band_weekly["pos_est"].resample("ME").mean()
    m["gap"] = m["sora"] - m["effr"]
    last = min(sora.index.max(), effr.index.max(), band_weekly.index.max())
    # A complete weekly month includes its final Friday. Daily rates must reach the last weekday.
    end = min(pd.offsets.BMonthEnd().rollback(sora.index.max()),
              pd.offsets.BMonthEnd().rollback(effr.index.max())) + pd.offsets.MonthEnd(0)
    m = m.loc[START:end].dropna()
    return m[m.index.map(lambda t: pd.offsets.Week(weekday=4).rollback(t) <= last)]


def regressions(m: pd.DataFrame) -> pd.DataFrame:
    specs = {"gap on slope": ["slope_est"], "gap on slope and pos": ["slope_est", "pos_est"]}
    samples = {f"{m.index[0]:%b %Y}-{m.index[-1]:%b %Y}": m,
               "EFFR >= 0.5% (exploratory: cut chosen after seeing the data)": m[m["effr"] >= 0.5]}
    rows = []
    for sname, d in samples.items():
        for name, cols in specs.items():
            X = np.column_stack([np.ones(len(d))] + [d[c].values for c in cols])
            b, se, r2 = ols_hac(d["gap"].values, X, NW_LAGS, d.index)
            row = {"sample": sname, "model": name, "months": len(d), "const": b[0], "const_se": se[0],
                   "coef_on_slope_est": b[1], "coef_on_slope_est_se": se[1], "r2": r2}
            if len(cols) == 2:
                row.update({"coef_on_pos_est": b[2], "coef_on_pos_est_se": se[2]})
            rows.append(row)
    return pd.DataFrame(rows).set_index(["sample", "model"])


def cut_sensitivity(m: pd.DataFrame, cuts=(0.0, 0.25, 0.5, 1.0, 1.5, 2.0)) -> pd.DataFrame:
    """Slope coefficient for every EFFR cut-off, with and without 2010-12 (poorly identified slope).
    The 0.5% cut in `regressions` was picked after seeing the data, so this shows how much hangs on it."""
    rows = []
    for drop in (False, True):
        d0 = m[(m.index.year < 2010) | (m.index.year > 2012)] if drop else m
        for c in cuts:
            d = d0[d0["effr"] >= c]
            X = np.column_stack([np.ones(len(d)), d["slope_est"].values])
            b, se, r2 = ols_hac(d["gap"].values, X, NW_LAGS, d.index)
            rows.append({"months used": "excl. 2010-12" if drop else "all", "EFFR at least (%)": c,
                         "months": len(d), "coef_on_slope_est": b[1], "coef_on_slope_est_se": se[1],
                         "t_stat": b[1] / se[1], "r2": r2})
    return pd.DataFrame(rows).set_index(["months used", "EFFR at least (%)"])


# --- outputs -------------------------------------------------------------------------------------
def run(ctx: dict | None = None) -> dict:
    from .band_report import build, HALF_WIDTH, WIDE_EXTRA
    ctx = ctx or build()
    sora, effr, sofr = load_sora(), load_nyfed("effr"), load_nyfed("sofr")
    C.PROCESSED.mkdir(parents=True, exist_ok=True)
    wk = ctx["wk"]
    hw = BD.half_width_path(ctx["st"], wk["t"], HALF_WIDTH, HALF_WIDTH + WIDE_EXTRA)
    bw = pd.DataFrame({"pos_est": BD.position(wk["y"].values, ctx["fit"].mid(wk["t"]), hw)}, index=wk.index)
    m = monthly_frame(ctx, sora, effr, bw)
    m.to_csv(C.PROCESSED / "rates_monthly.csv", float_format="%.4f")
    reg = regressions(m)
    _write(reg, "rates_regression", ".2f")
    cuts = cut_sensitivity(m)
    _write(cuts, "rates_regression_cut_sensitivity", ".2f")
    cip = cip_check(ctx["fx"], sora, sofr)
    if cip.dropna().empty:
        raise ValueError("No common dates for the swap check")
    _write(cip, "rates_cip_check", ".3f")
    corr = m[["gap", "slope_est", "pos_est"]].corr().loc["gap"]
    summary = {
        "months": len(m), "start": f"{m.index[0]:%Y-%m}", "end": f"{m.index[-1]:%Y-%m}",
        "gap_mean": round(m["gap"].mean(), 2), "corr_gap_slope_est": round(corr["slope_est"], 2),
        "corr_gap_pos_est": round(corr["pos_est"], 2),
        "latest_month": {k: round(float(v), 2) for k, v in m.iloc[-1].items()},
        "cip_latest": {k: (round(float(v), 3) if pd.notna(v) else None) for k, v in cip.dropna().iloc[-1].items()},
        "cip_latest_date": f"{cip.dropna().index[-1]:%Y-%m-%d}", "cip_days": int(cip.dropna().shape[0]),
        "sofr_minus_effr_median_bp_2022on": round(float(100 * (sofr - effr).dropna().loc["2022":].median()), 1),
    }
    (OUT_T / "rates_summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    _chart(m, cip)
    return {"summary": summary, "regression": reg.round(3).reset_index().to_dict("records")}


def _chart(m: pd.DataFrame, cip: pd.DataFrame) -> None:
    OUT_F.mkdir(parents=True, exist_ok=True)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 6.4), sharex=True, gridspec_kw={"height_ratios": [3, 2]})
    a1.plot(m.index, m["gap"], color=SERIES[0], lw=1.6, label="SORA minus EFFR (monthly average)")
    a1.plot(m.index, -m["slope_est"], color=SERIES[1], lw=1.6, drawstyle="steps-mid",
            label="Minus the estimated band slope (ESTIMATE)")
    c = cip.dropna()
    if len(c):
        a1.plot(c.index[-1], c["implied_gap_3m"].iloc[-1], "D", ms=7, color=INK,
                label=f"3M proxy using overnight SOFR, {c.index[-1]:%d %b %Y}")
    zlb = m["effr"] < 0.5                          # USD at the zero bound: the gap cannot open
    runs = (zlb != zlb.shift()).cumsum()[zlb]
    for i, (_, g) in enumerate(runs.groupby(runs)):
        for a in (a1, a2):
            a.axvspan(g.index[0] - pd.offsets.MonthBegin(1), g.index[-1], color="#e6e6e6", lw=0,
                      label="USD overnight rate below 0.5%" if (a is a1 and i == 0) else None)
    a1.axhline(0, color=INK2, lw=0.6)
    a1.set_ylim(min(-3.6, -m["slope_est"].max() - 0.4, m["gap"].min() - 0.4), max(1.4, m["gap"].max()+0.4))
    a1.set_ylabel("% p.a.")
    a1.legend(loc="upper left", ncol=2, fontsize=7.5, frameon=True, facecolor="white", edgecolor="#e6e6e6",
              framealpha=1)
    a1.set_title("SGD minus USD overnight rate vs. minus the estimated band slope (both % p.a.)",
                 loc="left", color=INK, fontsize=10.5)
    a2.plot(m.index, m["pos_est"], color=SERIES[2], lw=1.4, label="pos_t, monthly average (ESTIMATE)")
    for v in (-1, 1):
        a2.axhline(v, color=INK2, lw=0.9, ls="--")
    a2.axhline(0, color=INK2, lw=0.6)
    a2.set_ylim(min(-1.3, m["pos_est"].min()-0.12), max(1.3, m["pos_est"].max()+0.12))
    a2.set_ylabel("pos_t (ESTIMATE)")
    a2.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    save(fig, "rates_link.png", max(m.index[-1], c.index[-1]))
    plt.close(fig)
