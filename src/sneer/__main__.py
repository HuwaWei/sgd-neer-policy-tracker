"""Command line entry point: `python -m sneer <command>`.

snapshot   fetch and verify the dated FX inputs, then rebuild the study
download   fetch every raw file (S$NEER, decisions page, daily FX 2003-today, trade)
update     refresh only S$NEER, decisions and the current year of FX
data       rebuild data/mas_policy_decisions.csv and print a data-coverage report
basket     estimate the basket (Phase 2): tables in output/tables, charts in output/figures
band       estimate the policy band and position in band (Phase 3)
tracker    daily S$NEER proxy, daily position in band, event study (Phase 4)
rates      SORA and USD rates against the estimated band slope and position; CIP check (Phase 5)
usdsgd     the estimated band as USD/SGD levels (`usdsgd --rate 1.29335 --asof 2026-12-08`)
track      one command: update the data, then rebuild basket, band and tracker
           (`track --offline` skips the download and uses the cached raw files)
"""
from __future__ import annotations

import sys

import pandas as pd

from . import config as C
from . import download, parse


def build_data() -> None:
    dec = parse.load_decisions()
    out = C.DATA / "mas_policy_decisions.csv"
    if (C.RAW / "mas_past_policy_decisions.html").exists():
        dec.to_csv(out, index=False)
    else:
        print("MAS decisions page not downloaded: using the committed table (run `make download` to refresh)")
    print(f"{out.relative_to(C.ROOT)}: {len(dec)} decisions "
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


def track(offline: bool = False) -> None:
    """Update the data, then rebuild every output so tables and charts stay consistent."""
    from . import band_report, basket_report, rates, tracker
    if not offline:
        download.update_recent()
    build_data()
    basket_report.run()
    ctx = band_report.build()
    band_report.run(ctx)
    tracker.run(ctx)
    rates.run(ctx)
    print("\n" + (C.ROOT / "output/tables/tracker_summary.md").read_text())


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "data"
    if cmd == "snapshot":
        download.snapshot_fx()
        track(offline=True)
    elif cmd == "download":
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
    elif cmd == "tracker":
        import json
        from . import tracker
        print(json.dumps(tracker.run(), indent=1, default=str))
    elif cmd == "rates":
        import json
        from . import rates
        print(json.dumps(rates.run(), indent=1, default=str))
    elif cmd == "usdsgd":
        import argparse
        import json
        from . import usdsgd
        ap = argparse.ArgumentParser(prog="sneer usdsgd", description="Estimated band in USD/SGD terms.")
        ap.add_argument("--rate", type=float, required=True, help="USD/SGD on --asof")
        ap.add_argument("--asof", required=True, help="date of the rate, YYYY-MM-DD")
        ap.add_argument("--basket-move-pct", type=float, default=0.0,
                        help="basket log move in %% since the tracker summary date (0 if none)")
        ap.add_argument("--forward-to", default=None, help="also project the edges to this date")
        a = ap.parse_args(argv[1:])
        print(json.dumps(usdsgd.run(a.rate, a.asof, a.basket_move_pct, a.forward_to), indent=1))
    elif cmd == "track":
        track(offline="--offline" in argv[1:])
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
