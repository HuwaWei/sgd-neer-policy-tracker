r"""S$NEER basket reconstruction.

Model (levels)   \ln S_t = \alpha + \sum_i w_i \ln e_{i,t} + \varepsilon_t,   \sum_i w_i = 1,  w_i \ge 0
Model (changes)  \Delta\ln S_t = \sum_i w_i \Delta\ln e_{i,t} + u_t           (same constraints)

S_t is MAS's S$NEER, a weekly *average* dated on the Friday that ends the week. e_{i,t} is units of
currency i per S$, averaged over the same Mon-Fri SG business days (mean of daily logs; for daily moves of
~0.3% the gap to an arithmetic mean of levels is ~1e-6 and is ignored).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from . import parse

# HKD, AED, SAR and QAR are pegged to the USD: their weight is absorbed by USD (and their trade added to it).
BASKET = ["USD", "EUR", "CNY", "MYR", "JPY", "TWD", "KRW", "IDR", "THB", "INR", "AUD", "GBP", "PHP", "CHF"]
USD_PEGS = ["HKD", "AED", "SAR", "QAR"]
SAMPLE_START = "2006-01-01"  # first full year with daily INR
MIN_DAYS = 3                 # a week needs >= 3 daily fixes per currency


# --- data ----------------------------------------------------------------------
def weekly_panel(fx_sgd_per_unit: pd.DataFrame, sneer: pd.Series, ccys=BASKET, start=SAMPLE_START) -> pd.DataFrame:
    """Weekly means of daily ln e_{i,t} (Mon-Fri, labelled by Friday) joined to ln S$NEER."""
    loge = np.log(parse.foreign_per_sgd(fx_sgd_per_unit[ccys]))
    grp = loge.resample("W-FRI")
    weekly = grp.mean().where(grp.count() >= MIN_DAYS)
    panel = weekly.join(np.log(sneer).rename("y"), how="inner").loc[start:].dropna()
    return panel


# --- constrained least squares -----------------------------------------------------
def simplex_ls(X: np.ndarray, y: np.ndarray, intercept: bool) -> tuple[np.ndarray, float]:
    """min ||y - a - Xw||^2  s.t. sum(w) = 1, w >= 0.  Returns (w, a); a = 0 if no intercept.

    The intercept is unconstrained, so it is concentrated out by demeaning. SLSQP finds the active
    set (which weights are zero); the weights on that support are then solved exactly from the
    equality-constrained normal equations, and the KKT conditions are checked before returning.
    """
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    if intercept:
        xm, ym = X.mean(0), y.mean()
        Xc, yc = X - xm, y - ym
    else:
        Xc, yc = X, y
    scale = np.sqrt((Xc ** 2).sum() / Xc.size) or 1.0
    A, b = Xc / scale, yc / scale            # rescaling the objective does not change the minimiser
    G, h = A.T @ A, A.T @ b
    k = X.shape[1]
    res = minimize(lambda w: 0.5 * w @ G @ w - h @ w, np.full(k, 1.0 / k), jac=lambda w: G @ w - h,
                   method="SLSQP", bounds=[(0.0, 1.0)] * k,
                   constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1.0, "jac": lambda w: np.ones(k)}],
                   options={"ftol": 1e-14, "maxiter": 1000})
    # SLSQP's own flag is not trusted (it can stop on a line-search precision warning at the optimum):
    # polish on the support it found and accept only if the KKT conditions hold.
    w = _polish(G, h, res.x)
    if w is None:
        raise RuntimeError(f"Constrained LS failed KKT check (SLSQP: {res.message})")
    a = float(ym - xm @ w) if intercept else 0.0
    return w, a


def _polish(G: np.ndarray, h: np.ndarray, w0: np.ndarray, tol: float = 1e-7) -> np.ndarray | None:
    """Exact solution on the support of w0, then a KKT check; drop negative weights and retry."""
    k = len(h)
    support = w0 > 1e-9
    for _ in range(k):
        S = np.flatnonzero(support)
        m = len(S)
        K = np.zeros((m + 1, m + 1))
        K[:m, :m], K[:m, m], K[m, :m] = G[np.ix_(S, S)], 1.0, 1.0
        sol = np.linalg.lstsq(K, np.r_[h[S], 1.0], rcond=None)[0]
        if (sol[:m] < -1e-12).any():           # leave the most negative weight out and resolve
            support[S[np.argmin(sol[:m])]] = False
            continue
        w = np.zeros(k)
        w[S] = np.clip(sol[:m], 0.0, None)
        w /= w.sum()
        g = G @ w - h                            # gradient; at the optimum g_i = -mu on the support
        mu = -g[S].mean()                        # and g_i >= -mu off the support
        scale = max(1.0, np.abs(G).max())
        if np.all(np.abs(g[S] + mu) <= tol * scale) and np.all(g[~support] + mu >= -tol * scale):
            return w
        # a zero weight wants to enter: add the most violating one and resolve
        off = np.flatnonzero(~support)
        if len(off) == 0:
            return None
        support[off[np.argmin(g[off])]] = True
    return None


@dataclass
class Fit:
    weights: pd.Series
    alpha: float
    mode: str  # "levels" or "changes"


def fit(panel: pd.DataFrame, mode: str, ccys=BASKET) -> Fit:
    if mode == "levels":
        w, a = simplex_ls(panel[ccys].values, panel["y"].values, intercept=True)
    elif mode == "changes":
        d = panel[ccys + ["y"]].diff().dropna()
        w, a = simplex_ls(d[ccys].values, d["y"].values, intercept=False)
    else:
        raise ValueError(mode)
    return Fit(pd.Series(w, index=ccys, name=mode), a, mode)


# --- trade-weight basket -------------------------------------------------------------
def trade_weights(trade_by_ccy: pd.DataFrame, ccys=BASKET) -> pd.DataFrame:
    """Calendar-year total-trade shares (pegs added to USD), renormalised over the basket.

    Row Y holds the weights *used in year Y*, i.e. computed from trade in year Y-1 using the downloaded vintage.
    """
    t = trade_by_ccy.copy()
    t["USD"] = t["USD"] + t[USD_PEGS].sum(axis=1)
    annual = t[ccys].groupby(t.index.year).sum(min_count=12).dropna()
    shares = annual.div(annual.sum(axis=1), axis=0)
    shares.index = shares.index + 1
    return shares


def trade_index_changes(panel: pd.DataFrame, tw: pd.DataFrame, ccys=BASKET) -> pd.Series:
    r"""Weekly \Delta ln of a chain-linked trade-weighted index (weights reset each January)."""
    d = panel[ccys].diff()
    years = np.minimum(d.index.year, tw.index.max())
    W = tw.reindex(years).values
    return pd.Series((d.values * W).sum(axis=1), index=d.index).iloc[1:]


# --- fit statistics -------------------------------------------------------------------
def r2(actual: np.ndarray, pred: np.ndarray) -> float:
    actual, pred = np.asarray(actual), np.asarray(pred)
    return float(1 - ((actual - pred) ** 2).sum() / ((actual - actual.mean()) ** 2).sum())


def level_stats(dev_log: pd.Series) -> dict:
    """Tracking error of a log-level deviation, in % (100 x log points)."""
    d = 100 * dev_log.dropna()
    return {"rmse_pct": float(np.sqrt((d ** 2).mean())), "max_abs_pct": float(d.abs().max())}


def durbin_watson(resid: np.ndarray) -> float:
    resid = np.asarray(resid)
    return float((np.diff(resid) ** 2).sum() / (resid ** 2).sum())


def in_sample(panel: pd.DataFrame, f: Fit, ccys=BASKET) -> dict:
    X, y = panel[ccys], panel["y"]
    lvl = f.alpha + X.values @ f.weights.values
    if f.mode == "changes":   # no level information: anchor the cumulated fit at the first week
        lvl = lvl - lvl[0] + y.iloc[0]
    dev = y - lvl
    dy, dyhat = y.diff().iloc[1:], pd.Series(lvl, index=y.index).diff().iloc[1:]
    out = {"r2_levels": r2(y, lvl), "r2_changes": r2(dy, dyhat), "dw_levels": durbin_watson(dev.values)}
    out.update({f"level_{k}": v for k, v in level_stats(dev).items()})
    return out


# --- rolling, out-of-sample ----------------------------------------------------------
def rolling_oos(panel: pd.DataFrame, mode: str, window: int = 156, step: int = 13, ccys=BASKET,
                tw: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Re-estimate every `step` weeks on the previous `window` weeks; predict the next `step` weeks.

    mode "levels" / "changes" estimate weights; mode "trade" uses prior-year trade weights (no estimation).
    Level predictions are anchored on the last MAS print before the block (as a desk would use it):
        ln S_hat_{T+h} = ln S_T + w'(ln e_{T+h} - ln e_T)
    For mode "levels" the un-anchored prediction alpha + w' ln e_{T+h} is kept too.
    Returns (per-week predictions, weights at each re-estimation date).
    """
    X, y = panel[ccys].values, panel["y"].values
    idx = panel.index
    rows, wrows = [], []
    def trade_w(date):  # weights in force in that calendar year (last available year if beyond)
        return tw.loc[min(date.year, tw.index.max())].values

    for k in range(window, len(panel), step):
        alpha = np.nan
        if mode == "trade":
            w = trade_w(idx[k])
        else:
            f = fit(panel.iloc[k - window:k], mode, ccys)
            w, alpha = f.weights.values, f.alpha
        wrows.append(pd.Series(w, index=ccys, name=idx[k]))
        cum = 0.0  # cumulated predicted log change since the anchor week k-1
        for h, t in enumerate(range(k, min(k + step, len(panel))), start=1):
            wt = trade_w(idx[t]) if mode == "trade" else w
            dy_hat = wt @ (X[t] - X[t - 1])
            cum += dy_hat
            rows.append({
                "date": idx[t], "h": h, "dy": y[t] - y[t - 1], "dy_hat": dy_hat,
                "dev_anchored": y[t] - (y[k - 1] + cum),
                "dev_unanchored": y[t] - (alpha + w @ X[t]) if mode == "levels" else np.nan,
            })
    return pd.DataFrame(rows).set_index("date"), pd.DataFrame(wrows)


def oos_summary(pred: pd.DataFrame, horizons=(1, 2, 4, 13)) -> dict:
    out = {"oos_r2_changes": r2(pred["dy"], pred["dy_hat"]), "oos_weeks": int(len(pred))}
    for h in horizons:
        errors = pred.loc[pred["h"] == h, "dev_anchored"].dropna()
        out[f"h{h}_n"] = len(errors)
        s = level_stats(errors)
        out[f"h{h}_rmse_pct"], out[f"h{h}_max_abs_pct"] = s["rmse_pct"], s["max_abs_pct"]
    if pred["dev_unanchored"].notna().any():
        s = level_stats(pred["dev_unanchored"])
        out["unanchored_rmse_pct"], out["unanchored_max_abs_pct"] = s["rmse_pct"], s["max_abs_pct"]
    return out


def every_origin_errors(panel: pd.DataFrame, weights: pd.DataFrame, horizons=(1, 2, 4, 13),
                        ccys=BASKET) -> pd.DataFrame:
    r"""Out-of-sample errors with an anchor h weeks old, from EVERY week as anchor, not just the first week
    after each re-estimation. These are nowcasts, not forecasts: the exchange rates of week a+h are known.
    From anchor week a, using only weights fitted on data up to and including week a:

        \ln \hat S_{a+h} = \ln S_a + w'(\ln e_{a+h} - \ln e_a).

    `weights` are rolling_oos's re-estimation weights, dated by the first week they are applied to.
    """
    X, y = panel[ccys].values, panel["y"].values
    idx = panel.index
    first = idx.get_loc(weights.index[0]) - 1                  # first anchor with weights available
    rows = []
    for h in horizons:
        a = np.arange(first, len(panel) - h)
        W = weights[ccys].values[np.searchsorted(weights.index.values, idx[a + 1].values, side="right") - 1]
        dev = y[a + h] - (y[a] + ((X[a + h] - X[a]) * W).sum(axis=1))
        s = level_stats(pd.Series(dev))
        rows.append({"horizon_weeks": h, "weeks": len(a), "rmse_pct": s["rmse_pct"],
                     "max_abs_pct": s["max_abs_pct"]})
    return pd.DataFrame(rows).set_index("horizon_weeks")


# --- spurious-regression placebo ---------------------------------------------------------
def placebo_r2(panel: pd.DataFrame, n_sims: int = 200, seed: int = 7, ccys=BASKET) -> pd.DataFrame:
    """Fit the actual S$NEER on independent random walks with each currency's weekly volatility.

    Any levels R^2 here is spurious by construction; the constrained change-based R^2 can be negative.
    """
    rng = np.random.default_rng(seed)
    vol = panel[ccys].diff().std().values
    n, k = len(panel), len(ccys)
    y = panel["y"].values
    out = []
    for _ in range(n_sims):
        X = np.cumsum(rng.standard_normal((n, k)) * vol, axis=0)
        w, a = simplex_ls(X, y, intercept=True)
        wd, _ = simplex_ls(np.diff(X, axis=0), np.diff(y), intercept=False)
        out.append({"r2_levels": r2(y, a + X @ w), "r2_changes": r2(np.diff(y), np.diff(X, axis=0) @ wd)})
    return pd.DataFrame(out)
