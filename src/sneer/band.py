r"""Inference of the S$NEER policy band from MAS's decision history (all outputs are ESTIMATES).

Mid-point (log) path. Between re-centrings the mid grows at the policy slope g(u) (per annum, log):

    m_t = L_s + \int_{A_s}^{t} g(u)\,du ,

where A_s is the date of the last re-centring before t and L_s the mid set then. When MAS re-centres
"at the prevailing level of the S$NEER", L_s is observed: the daily proxy on the business day before the
announcement (MAS releases before the noon fix). Before 2006 (no daily basket) the last weekly print is used.
Apr 2011 ("to below prevailing level") gives no anchor, so that level is a free parameter.

Slope path. MAS's own wording is mapped to a small set of parameters theta:
  * "Set at 0%"                    -> g = 0 (known exactly)
  * "increase/reduce slightly"     -> g changes by +/- delta (one common step size)
  * "increase very slightly"       -> g changes by + delta/2 (assumption: half a "slightly" step)
  * unqualified "increase"/"reduce" -> g jumps to a new free level (Apr 2004, Apr 2010, Oct 2011, Jan 2015)
  * "-" (unchanged)                -> g unchanged.
m_t is then linear in theta and in the free levels, and is fitted by least squares to the weekly
ln S$NEER: the identifying assumption is that the S$NEER's deviation from mid averages zero over the
sample (it can sit in the upper or lower half for long spells; that is what pos_t measures).

The model starts at the Jan 2002 re-centring (the first anchor). Weekly prints are evaluated at mid-week
(Friday - 2 days), and the week containing each decision is excluded from the fit.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

DAYS_PER_YEAR = 365.25
START = pd.Timestamp("2002-01-02")


def _years(a: pd.Timestamp, b: pd.Timestamp) -> float:
    return (b - a).days / DAYS_PER_YEAR


# --- slope and segment structure from the decision table -------------------------------------
@dataclass
class Structure:
    params: list[str]                                     # names of theta
    slope_regimes: list[tuple[pd.Timestamp, pd.Timestamp, np.ndarray]]  # (start, end, coef on theta)
    anchors: list[dict]                                   # re-centrings: date, level (None if free), kind
    width_regimes: list[tuple[pd.Timestamp, pd.Timestamp, str]] = field(default_factory=list)


def build_structure(decisions: pd.DataFrame, end: pd.Timestamp) -> Structure:
    dec = decisions.copy()
    dec["date"] = pd.to_datetime(dec["date"])
    dec = dec[dec["date"] >= pd.Timestamp("2001-07-01")].sort_values("date")
    params = ["delta"]
    free_names = iter(["lvl_2004_04", "lvl_2010_04", "lvl_2011_10", "lvl_2015_01", "lvl_extra1", "lvl_extra2"])

    def vec(d: dict) -> dict:
        return dict(d)

    current: dict[str, float] = {}            # symbolic slope: {param: coefficient}
    starts, coefs = [], []
    for _, r in dec.iterrows():
        sc, size = r["slope_change"], r["slope_size"]
        new = None
        if sc == "set_zero":
            new = {}
        elif sc in ("increase", "decrease"):
            sign = 1.0 if sc == "increase" else -1.0
            if size == "slightly":
                new = vec(current); new["delta"] = new.get("delta", 0.0) + sign
            elif size == "very slightly":
                new = vec(current); new["delta"] = new.get("delta", 0.0) + 0.5 * sign
            else:                              # unqualified: a new free slope level
                name = next(free_names); params.append(name); new = {name: 1.0}
        if new is not None or not starts:
            current = new if new is not None else current
            starts.append(r["date"]); coefs.append(current)
    starts.append(end + pd.Timedelta(days=1))
    regimes = []
    for i in range(len(coefs)):
        c = np.array([coefs[i].get(p, 0.0) for p in params])
        regimes.append((starts[i], starts[i + 1], c))
    # re-centrings from the model start
    anchors = []
    for _, r in dec[dec["centre_change"] != "none"].iterrows():
        if r["date"] < START:
            continue
        anchors.append({"date": r["date"], "direction": r["centre_change"], "kind": r["centre_level"],
                        "level": None})
    first = dec[dec["date"] == START]
    if first.empty or first["centre_change"].iloc[0] == "none":
        raise ValueError("Model start must be a re-centring")
    for a in anchors:
        if a["kind"] != "prevailing":
            name = f"mid_{a['date']:%Y_%m}"
            params.append(name)
            a["free_param"] = name
    regimes = [(s, e, np.r_[c, np.zeros(len(params) - len(c))]) for s, e, c in regimes]
    # width regimes
    width, wstart, wr = "base", pd.Timestamp("1999-01-01"), []
    for _, r in dec.iterrows():
        if r["width_change"] == "widen":
            wr.append((wstart, r["date"], width)); width, wstart = "wide", r["date"]
        elif r["width_change"] == "narrow":
            wr.append((wstart, r["date"], width)); width, wstart = "base", r["date"]
    wr.append((wstart, end + pd.Timedelta(days=1), width))
    return Structure(params, regimes, anchors, wr)


def slope_at(st: Structure, theta: np.ndarray, dates) -> np.ndarray:
    dates = pd.DatetimeIndex(dates)
    out = np.full(len(dates), np.nan)
    for s, e, c in st.slope_regimes:
        m = (dates >= s) & (dates < e)
        out[m] = c @ theta
    return out


def design(st: Structure, times: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For each time: (row of Z on theta, index of the anchor/segment, known level offset or nan)."""
    times = pd.DatetimeIndex(times)
    adates = np.array([a["date"] for a in st.anchors], dtype="datetime64[ns]")
    seg = np.searchsorted(adates, times.values, side="right") - 1
    Z = np.zeros((len(times), len(st.params)))
    offset = np.full(len(times), np.nan)
    for j, t in enumerate(times):
        if seg[j] < 0:
            continue
        a = st.anchors[seg[j]]
        A = a["date"]
        for s, e, c in st.slope_regimes:
            lo, hi = max(s, A), min(e, t)
            if hi > lo:
                Z[j] += c * _years(lo, hi)
        if a["level"] is None:
            Z[j, st.params.index(a["free_param"])] += 1.0
            offset[j] = 0.0
        else:
            offset[j] = a["level"]
    return Z, seg, offset


@dataclass
class BandFit:
    st: Structure
    theta: np.ndarray
    resid: pd.Series            # weekly deviation from mid used in the fit (log)
    fit_mask: pd.Series

    def mid(self, times, theta=None, levels=None) -> np.ndarray:
        th = self.theta if theta is None else theta
        st = self.st
        if levels is not None:
            st = _with_levels(st, levels)
        Z, seg, off = design(st, times)
        return off + Z @ th


def _with_levels(st: Structure, levels: list) -> Structure:
    anchors = [dict(a, level=(lv if a["level"] is not None else None)) for a, lv in zip(st.anchors, levels)]
    return Structure(st.params, st.slope_regimes, anchors, st.width_regimes)


def set_anchor_levels(st: Structure, sneer: pd.Series, daily: pd.DataFrame | None) -> Structure:
    """Observed mid at each 'prevailing level' re-centring: proxy on the last business day before it."""
    lns = np.log(sneer)
    for a in st.anchors:
        if a["kind"] != "prevailing":
            continue
        D = a["date"]
        src, lvl = "weekly print", lns.loc[:D - pd.Timedelta(days=1)].iloc[-1]
        if daily is not None:
            prev = daily.loc[:D - pd.Timedelta(days=1), "ln_proxy"]
            if len(prev) and (D - prev.index[-1]).days <= 5:
                src, lvl = "daily proxy, day before", prev.iloc[-1]
        a["level"], a["source"] = float(lvl), src
    return st


def weekly_frame(sneer: pd.Series, decisions: pd.DataFrame) -> pd.DataFrame:
    """Weekly ln S$NEER from START with mid-week time stamps and decision-week flags."""
    s = np.log(sneer.loc[START - pd.Timedelta(days=7):])
    df = pd.DataFrame({"y": s})
    df["t"] = df.index - pd.Timedelta(days=2)
    mon = df.index - pd.Timedelta(days=4)
    dd = pd.to_datetime(decisions["date"]).values
    df["decision_week"] = [bool(((dd >= m.to_datetime64()) & (dd <= f.to_datetime64())).any())
                           for m, f in zip(mon, df.index)]
    return df[df["t"] > START]


def fit_band(st: Structure, wk: pd.DataFrame, delta: float | None = None) -> BandFit:
    """Least squares for theta. If `delta` is given (log units per year) the step size is fixed at it
    and only the free slope levels and free mid levels are estimated."""
    Z, seg, off = design(st, wk["t"])
    mask = (~wk["decision_week"]).values & (seg >= 0)
    y = wk["y"].values - off
    theta = _solve(Z[mask], y[mask], delta)
    resid = pd.Series(wk["y"].values - (off + Z @ theta), index=wk.index)
    return BandFit(st, theta, resid, pd.Series(mask, index=wk.index))


def _solve(Z: np.ndarray, y: np.ndarray, delta: float | None) -> np.ndarray:
    if delta is None:
        return np.linalg.lstsq(Z, y, rcond=None)[0]
    rest = np.linalg.lstsq(Z[:, 1:], y - Z[:, 0] * delta, rcond=None)[0]
    return np.r_[delta, rest]


def free_trend_slopes(wk: pd.DataFrame, decisions: pd.DataFrame) -> pd.DataFrame:
    """Unrestricted OLS trend of ln S$NEER within each decision-to-decision regime (for comparison)."""
    d = sorted(pd.to_datetime(decisions["date"]))
    rows = []
    for a, b in zip(d, d[1:] + [wk.index[-1] + pd.Timedelta(days=1)]):
        x = wk[(wk["t"] > a) & (wk["t"] < b) & ~wk["decision_week"]]
        if len(x) < 8:
            continue
        tt = np.array([_years(a, t) for t in x["t"]])
        g = np.polyfit(tt, x["y"].values, 1)[0]
        rows.append({"from": a.date(), "to": b.date(), "weeks": len(x), "trend_pct_pa": 100 * g})
    return pd.DataFrame(rows)


def half_width_path(st: Structure, times, base: float, wide: float) -> np.ndarray:
    times = pd.DatetimeIndex(times)
    out = np.full(len(times), base)
    for s, e, kind in st.width_regimes:
        if kind == "wide":
            out[(times >= s) & (times < e)] = wide
    return out


# --- uncertainty ---------------------------------------------------------------------------
def bootstrap(fit: BandFit, wk: pd.DataFrame, n: int = 1000, block: int = 26,
              delta_range=(0.0045, 0.0065), anchor_sd_daily: float = 0.0015, anchor_sd_weekly: float = 0.003,
              hw_range=(0.015, 0.025), seed: int = 11) -> dict:
    """Uncertainty draws for the band.

    Each draw: (i) step size delta ~ U(delta_range); (ii) the free slope and mid levels re-estimated on
    a moving-block bootstrap of the weekly residuals (blocks of `block` weeks keep their autocorrelation);
    (iii) every observed anchor shifted by N(0, sd) for measurement error; (iv) base half-width
    ~ U(hw_range). Returns arrays of theta, anchor levels and half-widths.
    """
    rng = np.random.default_rng(seed)
    st = fit.st
    Z, seg, off = design(st, wk["t"])
    mask = fit.fit_mask.values
    e = fit.resid.values[mask]
    Zm, offm, segm = Z[mask], off[mask], seg[mask]
    yhat = offm + Zm @ fit.theta
    base_levels = [a["level"] for a in st.anchors]
    thetas, levels, hws = [], [], []
    nb = int(np.ceil(len(e) / block))
    for _ in range(n):
        starts = rng.integers(0, len(e) - block, nb)
        estar = np.concatenate([e[s_:s_ + block] for s_ in starts])[:len(e)]
        lv = []
        for a in st.anchors:
            if a["level"] is None:
                lv.append(None)
            else:
                sd = anchor_sd_daily if a.get("source", "").startswith("daily") else anchor_sd_weekly
                lv.append(a["level"] + rng.normal(0, sd))
        shift = np.array([(lv[k] - base_levels[k]) if lv[k] is not None else 0.0 for k in segm])
        th = _solve(Zm, yhat + estar - offm - shift, rng.uniform(*delta_range))
        thetas.append(th); levels.append(lv); hws.append(rng.uniform(*hw_range))
    return {"theta": np.array(thetas), "levels": levels, "half_width": np.array(hws)}


def band_paths(fit: BandFit, draws: dict, times, wide_extra: float) -> tuple[np.ndarray, np.ndarray]:
    """Mid and half-width paths for every draw: arrays of shape (n_draws, len(times))."""
    times = pd.DatetimeIndex(times)
    Z, seg, _ = design(fit.st, times)
    known = np.array([a["level"] is not None for a in fit.st.anchors])
    wide = half_width_path(fit.st, times, 0.0, 1.0)          # 1 inside a wide-band regime
    mids, hws = [], []
    for th, lv, hw in zip(draws["theta"], draws["levels"], draws["half_width"]):
        lvl = np.array([v if v is not None else 0.0 for v in lv])
        off = np.where((seg >= 0) & known[np.clip(seg, 0, None)], lvl[np.clip(seg, 0, None)], 0.0)
        off[seg < 0] = np.nan
        mids.append(off + Z @ th)
        hws.append(hw + wide * wide_extra)
    return np.array(mids), np.array(hws)


# --- MAS's own description of the S$NEER's position -------------------------------------------
_RULES = {
    "upper": lambda p: p > 0,
    "top": lambda p: p > 0.5,
    "lower": lambda p: p < 0,
    "mid": lambda p: abs(p) < 0.5,
}


# A hand-coded label counts as supported only if its stored MAS sentence contains one of these phrases.
LABEL_KEYWORDS = {"upper": ("upper half",), "lower": ("lower half",),
                  "top": ("upper end", "upper bound", "top of the"),
                  "mid": ("mid-point", "centre of the policy band", "middle of the policy band")}


def label_supported(label: str, text: str) -> bool:
    """Mechanical check that MAS's own stored sentence backs a hand-coded label."""
    t = (text or "").lower()
    return any(k in t for k in LABEL_KEYWORDS.get(label, ()))


def score_statements(pos: pd.Series, labels: pd.DataFrame, decisions: pd.DataFrame,
                     wk: pd.DataFrame) -> pd.DataFrame:
    """Compare estimated pos_t with MAS's wording in each statement.

    period label: mean pos over the weeks since the previous decision (decision weeks excluded);
    current label: mean pos over the last two full weeks before the statement.
    Rules: upper -> pos > 0; lower -> pos < 0; top -> pos > 0.5; mid -> |pos| < 0.5.
    """
    dd = sorted(pd.to_datetime(decisions["date"]))
    rows = []
    for _, r in labels.iterrows():
        D = pd.Timestamp(r["date"])
        prev = max([x for x in dd if x < D], default=None)
        if prev is None or D <= START:
            continue
        ok = ~wk["decision_week"]
        for kind, lab in (("period", r["period_label"]), ("current", r["current_label"])):
            if not isinstance(lab, str) or not lab:
                continue
            if kind == "period":
                sel = pos[(wk["t"] > prev) & (wk.index < D) & ok]
            else:
                sel = pos[(wk.index < D - pd.Timedelta(days=2)) & ok].iloc[-2:]
            if sel.empty:
                continue
            p = float(sel.mean())
            rows.append({"date": D.date(), "kind": kind, "mas_label": lab, "model_pos_est": p,
                         "agree": bool(_RULES[lab](p)),
                         "text_supports_label": label_supported(lab, r.get("mas_text", ""))})
    return pd.DataFrame(rows)


def position(y: np.ndarray, mid: np.ndarray, half_width: np.ndarray) -> np.ndarray:
    r"""pos_t = (\ln S_t - \ln mid_t) / (width_t / 2): -1 floor, +1 ceiling."""
    return (y - mid) / half_width
