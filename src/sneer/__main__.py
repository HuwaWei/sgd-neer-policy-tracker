"""Command line entry point: `python -m sneer <command>`.

download   fetch every raw file (S$NEER, decisions page, daily FX 2003-today, trade)
update     refresh only S$NEER, decisions and the current year of FX
data       rebuild data/mas_policy_decisions.csv and print a data-coverage report
basket     estimate the basket (Phase 2): tables in output/tables, charts in output/figures
band       estimate the policy band and position in band (Phase 3)
"""
from __future__ import annotations

import sys

import pandas as pd

from . import config as C
from . import download, parse


def build_data() -> None:
    dec = parse.load_decisions()
    out = C.DATA / "mas_policy_decisions.csv"
    dec.to_csv(out, index=False)
    print(f"Wrote {out.relative_to(C.ROOT)}: {len(dec)} decisions "
          f"{dec['date'].min()} to {dec['date'].max()}, {int(dec['off_cycle'].sum())} off-cycle")

    s = parse.load_sneer()
    print(f"S$NEER weekly: {len(s)} obs, {s.index.min().date()} to {s.index.max().date()}, "
          f"weekdays={sorted(set(s.index.day_of_week))} (4 = Friday)")

    fx = parse.load_fx_daily()
    first = fx.apply(pd.Series.first_valid_index)
    # first calendar year with >= 200 observations, i.e. genuinely daily data
    cov = []
    for c in fx.columns:
        x = fx[c].dropna()
        yearly = x.groupby(x.index.year).size()
        daily_from = next((y for y, n in yearly.items() if n >= 200), None)
        cov.append({"ccy": c, "first_obs": first[c].date(), "first_daily_year": daily_from,
                    "last_obs": x.index.max().date(), "n_obs": len(x)})
    cov = pd.DataFrame(cov).set_index("ccy")
    print("\nMAS daily FX coverage (S$ per unit):")
    print(cov.to_string())

    tr = parse.load_trade_by_currency()
    print(f"\nTrade by market: {tr.index.min()} to {tr.index.max()}")
    last12 = tr.iloc[-12:].sum()
    share = (last12.drop("TOTAL") / last12["TOTAL"] * 100).sort_values(ascending=False)
    print("Share of total merchandise trade, last 12 months (%):")
    print(share.round(1).to_string())


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "data"
    if cmd == "download":
        download.download_all()
    elif cmd == "update":
        download.update_recent()
    elif cmd == "data":
        build_data()
    elif cmd == "basket":
        import json
        from . import basket_report
        print(json.dumps(basket_report.run(), indent=1))
    elif cmd == "band":
        import json
        from . import band_report
        print(json.dumps(band_report.run(), indent=1, default=str))
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
