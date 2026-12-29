r"""Daily S$NEER proxy between MAS's weekly prints.

For business day d, let w* be the latest MAS week (ending Friday) that finished before d. With the basket
weights w in force on d,

    \ln \hat S_d = \ln S_{w*} + \sum_i w_i (\ln e_{i,d} - \overline{\ln e}_{i,w*}),

i.e. the proxy is chain-linked to MAS's weekly average and only the basket's move since that week is
estimated. Weights are the rolling change-based weights from Phase 2 in force on d (the first set is
used before the first re-estimation date).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import basket as B
from . import config as C
from . import parse


def weights_asof(weights: pd.DataFrame, dates: pd.DatetimeIndex) -> pd.DataFrame:
    """Weights in force on each date: last re-estimation on or before it.

    Dates before the first re-estimation get the FIRST set (back-filled). Those rows use weights estimated
    later, so they are retrospective, not live: `daily_proxy` flags them (`weights_backfilled`) and the proxy
    check drops them before scoring (the first fit is dated 2 Jan 2009, so 29-31 Dec 2008 are back-filled)."""
    pos = np.searchsorted(weights.index.values, dates.values, side="right") - 1
    return pd.DataFrame(weights.values[np.clip(pos, 0, None)], index=dates, columns=weights.columns)


def release_dates(weeks: pd.DatetimeIndex, monthly: bool = False) -> pd.DatetimeIndex:
    """Assumed release date of the print for each week (Friday). See the publication-lag note in config.py."""
    if not monthly:
        return weeks + pd.Timedelta(days=C.PUB_LAG_DAYS)
    last_friday = pd.offsets.LastWeekOfMonth(weekday=4)
    return pd.DatetimeIndex([last_friday.rollforward(w.replace(day=1)) for w in weeks]) + pd.Timedelta(
        days=C.MONTHLY_LAG_DAYS)


def daily_proxy(fx_sgd_per_unit: pd.DataFrame, sneer: pd.Series, weights: pd.DataFrame,
                ccys=B.BASKET, lag_weeks: int = 1, monthly: bool = False) -> pd.DataFrame:
    """Daily ln S$NEER proxy. Columns: ln_proxy, anchor_week, ln_anchor.

    lag_weeks = 1 anchors on the last week that has ended (the print is assumed known). lag_weeks = 2
    anchors on the latest print already released if each one appears ten days after its week ends, so during
    week w that is the print for w - 2. monthly = True instead assumes MAS releases a month of prints together,
    which leaves the anchor up to about seven weeks old."""
    if lag_weeks not in (1, 2):
        raise ValueError("Expected one or two weeks")
    loge = np.log(parse.foreign_per_sgd(fx_sgd_per_unit[ccys])).dropna()
    grp = loge.resample("W-FRI")
    week_mean = grp.mean().where(grp.count() >= B.MIN_DAYS)
    lns = np.log(sneer)
    weeks = lns.index.intersection(week_mean.dropna().index)
    days = loge.index
    # anchor: the last MAS week whose Friday is strictly before d (lag_weeks = 1), or the one before it
    if not len(weeks):
        raise ValueError("No overlapping weekly observations")
    k = np.searchsorted(weeks.values, days.values, side="left") - 1
    if lag_weeks == 2 or monthly:
        # Use the actual calendar. A missing print or a truncated file must
        # not cost an extra week once the most recent release is available.
        k = release_dates(weeks, monthly).searchsorted(days, side="right") - 1
    ok = k >= 0
    days, k = days[ok], k[ok]
    anchor = weeks[k]
    W = weights_asof(weights[ccys], days).values
    move = loge.loc[days, ccys].values - week_mean.loc[anchor, ccys].values
    out = pd.DataFrame({
        "ln_proxy": lns.loc[anchor].values + (W * move).sum(axis=1),
        "anchor_week": anchor,
        "ln_anchor": lns.loc[anchor].values,
        "weights_backfilled": days < weights.index[0],
    }, index=days)
    out.index.name = "date"
    return out
