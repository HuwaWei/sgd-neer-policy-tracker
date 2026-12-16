# MAS January 2027 preview: a hold, with the S\$ already in the upper half

*Written 13 Dec 2026; step sizes corrected 15 Dec 2026; MAS's December forecaster survey added 16 Dec 2026. Levels as of the 11 Dec 2026 close. MAS's statement is due no later than 29 Jan 2027.*
*Independent research for information only, not investment advice. The band is an ESTIMATE (see [band.md](band.md)).*

## The call

**MAS holds in January: slope, width and centre unchanged.** I put the odds at about 75% hold and 25% a
slight slope increase. Those odds are my judgement, not a model output.

| | Level on 11 Dec 2026 (ESTIMATE) |
|---|---|
| S$NEER proxy | 142.26 (142.21 on 8 Dec, rolled forward by the basket's +0.03% move) |
| Position in band | +0.76 at the central 0.50pp step size (+0.27 at 0.60pp) |
| Room to the ceiling | 0.48% (1.46% at 0.60pp) |
| USD/SGD at the ceiling / mid / floor | **1.2914 / 1.3175 / 1.3441** (0.60pp: 1.2788 / 1.3046 / 1.3310) |
| Same edges on 29 Jan 2027, same cross rates | 1.2892 / 1.3152 / 1.3418 (0.60pp: 1.2762 / 1.3020 / 1.3283) |
| USD/SGD close, 11 Dec | 1.2975 |

The USD/SGD levels hold every other basket currency fixed against the US dollar, so the S$NEER and S\$/USD move
one for one ([`usdsgd.py`](../src/sneer/usdsgd.py)). If the dollar moves against the rest of the basket,
USD/SGD can move a long way while the S$NEER barely changes, so these are a reading at today's crosses, not
levels MAS defends.

## Why a hold

- **Core inflation fell to 1.5% in October**, from 2.0% in September, the bottom of MAS's 1.5–2.0% forecast
  for 2026. Headline CPI was 1.9%. The drop was mostly lower electricity tariffs and services
  (MAS and the Ministry of Energy, Trade and Industry, METI, 23 Nov 2026).
- **MAS has already tightened twice this year**, in April (slope up "slightly") and July ("very slightly"),
  and held in October. Its October statement says the current band already lets the S$NEER keep
  strengthening to offset imported inflation.
- **The S\$ is already in the upper half.** At the central estimate the S$NEER is about three quarters of the
  way from the mid-point to the ceiling, which delivers the tightening MAS wants without a new move.
- **Most of the Street expects a hold.** After October, Maybank, OCBC and JPMorgan expected a hold, and UOB
  put the odds of a January slope increase at 30% (14 Oct 2026). OCBC repeated the hold call after the
  October CPI (25 Nov 2026).
- **MAS's own survey points the same way.** In the Survey of Professional Forecasters released on 15 Dec
  2026 (sent out on 24 Nov), most respondents expect no change in January. 10.5% expect a steeper slope, up
  from 5.3% in September, and none expects a change to the band's width or centre. The median forecast for
  2026 core inflation fell to 1.7%, from 1.9%.

## What argues for a tightening

- **Growth is strong.** Q3 GDP grew 6.1% year on year and the 2026 forecast is about 6.0%, with 2.5–4.5% in
  2027 (METI, 24 Nov 2026). MAS expects the positive output gap to narrow through 2027 (14 Oct 2026).
- **MAS expects core to pick up in Q1 2027** before easing from mid-2027, and calls the risks to inflation
  "tilted to the upside".
- **HSBC expects a slope increase in January**, to 1.5% (14 Oct 2026). On this project's estimate of the
  current slope (1.25%), that is a "very slight" step of δ/2 = 0.25pp. A "slight" step (δ = 0.50pp) would
  take the slope to 1.75%. MAS does not publish the slope, so HSBC may start from a different estimate.

## What each outcome means for the S\$

- **Hold:** holds barely move the S$NEER on the day in this project's event study
  ([tracker.md](tracker.md)). With only about 0.5% to the ceiling at the central estimate, there is little room
  for further S\$ outperformance against the basket, so USD/SGD then follows the US dollar's broad direction.
- **Slight slope increase:** slope-only tightenings lifted the S$NEER by about 0.2% on the day (n = 9). At fixed
  crosses that is USD/SGD about 0.2% lower, around 1.295 from 1.2975, and a ceiling path rising
  0.50pp a year faster (0.25pp for a "very slight" step).

## What would make me wrong

- November or December core CPI (due late December and late January) back above 2.0% and rising.
- The S$NEER pressing against the ceiling: below about **1.291** in USD/SGD at today's crosses (central
  estimate). MAS would then have to decide whether to re-centre the band, which a hold call does not cover.

## How to reproduce

```bash
PYTHONPATH=src python3 -m sneer usdsgd --rate 1.29754 --asof 2026-12-11 --basket-move-pct 0.032 --forward-to 2027-01-29
```

This reads `output/tables/tracker_summary.json` (8 Dec 2026) and writes
[`band_usdsgd.md`](../output/tables/band_usdsgd.md) and `band_usdsgd.json`. The +0.032% basket move is a supplied input attributed to Twelve Data daily closes retrieved on 13 December. The underlying closing quotes are absent from this archive, so the command reproduces the conversion only. Use the [156-week weights](../output/tables/basket_weights.csv) in the `changes_last156w` column, divided by 100. For each currency, let q be units of that currency per USD (USD = 1) and U be SGD per USD. The contribution in percentage points is `100 * weight * log((q_11 / U_11) / (q_08 / U_08))`. Invert USD-per-currency quotes first, then sum the 14 contributions. Use consistent fixing times. Moving from an 8 December noon estimate to closing quotes introduces a timing difference. MAS's own daily fixes for those days were not
available when this was written. Running `make track` refreshes the tracker summary. Run `usdsgd` separately with matching dates and quotes to update the translated band.

**Sources.** MAS Monetary Policy Statement, 14 Oct 2026. MAS/METI Consumer Price Developments in October 2026
(23 Nov 2026), via Malay Mail. METI GDP release and forecasts (24 Nov 2026), via Malay Mail. Economist views:
Longbridge (14 Oct 2026) and FF News on OCBC (25 Nov 2026). MAS Survey of Professional Forecasters, December
2026 (15 Dec 2026), via The Online Citizen. USD/SGD and crosses: Twelve Data daily closes,
retrieved 13 Dec 2026.


### Checking the supplied move with licensed closing quotes

Run the following from the repository root with `PYTHONPATH=src`. The local file `private/crosses.csv` needs one row per currency, including SGD and USD, and columns `currency,2026-12-08,2026-12-11` in currency units per USD. The first row of the weights file supplies the header. Use the weights from the original 8 December tracker run.

```python
import pandas as pd
from sneer.usdsgd import basket_contributions

weights = pd.read_csv("output/tables/basket_weights.csv", index_col=0)["changes_last156w"]
quotes = pd.read_csv("private/crosses.csv", index_col="currency")
parts = basket_contributions(weights, quotes["2026-12-08"], quotes["2026-12-11"])
print(parts, "Total move (%)", parts.sum())
```

Compare the rounded total with +0.032% before using the supplied move. Changes in timestamps, quote direction or the weight vintage can affect the result.
