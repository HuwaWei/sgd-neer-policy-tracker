# MAS January 2027 preview: why I expect a hold

*Written 13 Dec 2026; call last reviewed 17 Dec 2026; data update added 30 Dec 2026; economists' views corrected 31 Dec 2026. MAS's statement is due no later than 29 Jan 2027.*
*Independent research for information only, not investment advice. The band is an ESTIMATE (see [band.md](band.md)).*

## The call

**MAS holds in January: slope, width and centre unchanged.** I put the odds at about 75% hold and 25% a
slight slope increase. Those odds are my judgement, not a model output.

| | Level on 8 Dec 2026 (ESTIMATE) |
|---|---|
| S$NEER proxy (trade-weighted Singapore dollar index) | 142.21 (tracker summary date) |
| Position in band | +0.75 at the central 0.50pp step size (+0.26 at 0.60pp) |
| Room to the ceiling | 0.50% (1.48% at 0.60pp) |
| USD/SGD at the ceiling / mid / floor | **1.2874 / 1.3134 / 1.3399** (0.60pp: 1.2748 / 1.3006 / 1.3269) |
| Same edges on 29 Jan 2027, same cross rates | 1.2851 / 1.3110 / 1.3375 (0.60pp: 1.2721 / 1.2978 / 1.3240) |
| USD/SGD input, 8 Dec | MAS noon fix, aligned with the basket |

**Level to watch: USD/SGD at about 1.287.** With the other basket currencies unchanged against the US dollar, that is where the
S$NEER would press the estimated ceiling (1.2748 at a 0.60pp step).

Position runs from −1 at the floor to +1 at the ceiling. The step size is how much a "slight" MAS change adds to the band's
yearly slope. MAS does not publish it, so both 0.50pp and 0.60pp are shown.

The USD/SGD levels hold every other basket currency fixed against the US dollar, so the S$NEER and USD/SGD move
one for one in opposite log directions ([`usdsgd.py`](../src/sneer/usdsgd.py)). If the US dollar strengthens against every other basket
currency while the Singapore dollar holds its value against them, a 1% USD/SGD rise lowers the S$NEER by about 0.235% in log terms, given the fitted 23.5% USD weight. The edge estimates therefore change with the non-USD crosses. At a 0.65pp step the proxy is close to the mid-point (+0.02), with 1.96% to the ceiling. That assumption matches as many statement labels as the reference case.

## Update, 30 December: November inflation came in higher

Core inflation rose to **1.9%** year on year in November from 1.5% in October, above the 1.7% economists expected, and
core prices rose 0.3% on the month. Headline CPI was 2.3%, from 1.9%. Services inflation rose to 1.6% from 1.1%. MAS and
METI now expect core to average 1.7% in 2026, inside their earlier 1.5–2.0% range (23 Dec 2026).

This undoes most of October's fall, which was my first argument for a hold. It does not reach the level that would
change the call (above 2.0% and rising, below), and economists at OCBC and UOB still expected a hold after the release.
RHB sees room for a 0.25pp slope increase in the first half of 2027 but still leans towards a long hold. **The 75% odds above were set before this release.** December
core CPI, due in late January, matters more now.

## Why a hold

- **Core inflation fell to 1.5% year on year in October**, from 2.0% in September. *(November reversed most of this:
  see the update above.)* That was one month's print;
  MAS's 1.5–2.0% forecast is for the 2026 average, and forecasters' median for that average is now 1.7%
  (survey below), inside MAS's range. Headline CPI was 1.9%. Services and electricity & gas both pulled core down: airfares and
  healthcare costs rose more slowly, and electricity prices also rose more slowly (MAS and the Ministry of Energy, Trade and Industry, METI, 23 Nov 2026).
- **MAS has already tightened twice this year**, in April (slope up "slightly") and July ("very slightly"),
  and held in October. Its October statement says the current band "will allow the S$NEER to continue to
  strengthen and lean against the anticipated near-term rise in imported inflation".
- **The reference estimate puts the S$NEER in the upper half.** That would be consistent with some restraint on imported inflation, although the slope sensitivity weakens this argument.
- **Most of the Street expects a hold.** After October, Maybank and JPMorgan expected a hold into 2027 and OCBC a
  hold at least until January. UOB also expected a hold but put the odds of a January slope increase at 30%
  (14 Oct 2026). OCBC repeated the hold call after the October and November CPI (25 Nov and 23 Dec 2026).
- **MAS's own survey points the same way.** In the December 2026 Survey of Professional Forecasters (sent out
  on 24 Nov), 89.5% of respondents expect no change in January and 10.5% expect a steeper slope, against
  94.7% and 5.3% in September. None expects a change to the band's width or centre. The median forecast for
  2026 core inflation fell to 1.7%, from 1.9%.

## What argues for a tightening

- **Growth is strong.** Q3 GDP grew 6.1% year on year and the 2026 forecast is about 6.0%, with 2.5–4.5% in
  2027 (METI, 24 Nov 2026). MAS expects the positive output gap to narrow through 2027 (14 Oct 2026).
- **MAS expects core to pick up in Q1 2027** before easing more clearly from mid-2027, and says the risks to
  inflation are "tilted to the upside" (23 Nov 2026). Its 2027 forecast for core is 1.5–2.5%.
- **HSBC expects a slope increase in January** of 0.25pp, to 1.5% (14 Oct 2026). HSBC therefore puts the current
  slope at 1.25%, the same as this project, UOB and RHB. In this project's terms its call is a "very slight" step
  (δ/2). A "slight" step (δ = 0.50pp) would take the slope to 1.75%. MAS does not publish the slope.

## The ringgit and Bank Negara Malaysia

- **Bank Negara Malaysia decides first.** Its next meeting ends on 21 January 2027, before MAS's deadline. It held the
  Overnight Policy Rate at 2.75% on 5 November, and some houses, OCBC among them, expect 3.00%.
- **The ringgit is one of the larger basket weights**, 10.1% on the latest fit (ESTIMATE). If the Singapore dollar falls
  1% against the ringgit alone, the S$NEER falls by about 0.10%. That adds a fifth to the 0.50% of estimated room at
  the reference step, and moves the USD/SGD ceiling from 1.2874 to about 1.2861 at unchanged USD/SGD.
- **So a Bank Negara hike that lifts the ringgit gives MAS slightly more room, not less.** The effect is small next to the
  gap between the 0.50pp and 0.60pp readings. For SGD/MYR itself the policy gap matters more than the band: MAS sets a
  path for the basket, while Bank Negara sets an interest rate, so the two can tighten at different times.

## What each outcome means for the S\$

- **Hold.** The average decision-day basket move on holds was −0.05% across 26 cases in the [event study](tracker.md). Cross rates, new information and a rising mid-point could still move USD/SGD.
- **Slight slope increase.** The average move around nine slope-only tightenings was +0.20% on the day. A repeat at unchanged crosses would take USD/SGD to about 1.291 from the 8 December noon fix. A “slight” change adds 0.50pp to the annual slope under the reference assumption. These are scenarios, not causal predictions.

## What would make me wrong

- November or December core CPI back above 2.0% and rising. November was 1.9%. December is due in late January.
- Persistent pressure near the estimated ceiling alongside renewed inflation. At the 8 December crosses, the ceiling maps to about **1.2874**, or **1.2748** at a 0.60pp step. An approach to an estimated edge could prompt intervention or a policy review. It does not require re-centring.

## How to reproduce

Run `make snapshot` in a fresh checkout as described in the [README](../README.md). It writes the [USD/SGD scenarios](../output/tables/band_usdsgd.md) and [January projections](../output/tables/band_usdsgd.json) from the matched noon fix. The January values hold cross rates and the estimated slope constant, using 365.25 days per year. The separate `usdsgd` command accepts a user-supplied quote and overwrites those files.

**Sources.**
- MAS, [Monetary Policy Statement, 14 Oct 2026](https://www.mas.gov.sg/news/monetary-policy-statements/2026/mas-monetary-policy-statement-14oct26), and earlier 2026 statements listed in [`mas_policy_decisions.csv`](../data/mas_policy_decisions.csv).
- MAS and METI, [Consumer Price Developments in October 2026](https://www.mas.gov.sg/news/consumer-price-developments/2026/consumer-price-developments-in-october-2026) (23 Nov 2026).
- MAS and METI, [Consumer Price Developments in November 2026](https://www.mas.gov.sg/news/consumer-price-developments/2026/consumer-price-developments-in-november-2026) (23 Dec 2026).
- Business Times via Longbridge, [economists on the November data](https://longbridge.com/news/309584596) (23 Dec 2026, secondary report).
- BNM, [Monetary Policy Statement, 5 Nov 2026](https://www.bnm.gov.my/-/monetary-policy-statement-05112026), including the 2027 meeting dates.
- METI via SingStat, [Performance of the Singapore economy, 3Q 2026](https://www.singstat.gov.sg/news/performance-of-singapore-economy-3q2026) (24 Nov 2026).
- MAS, [Survey of Professional Forecasters, December 2026](https://www.mas.gov.sg/-/media/mas-media-library/monetary-policy/mas-survey-of-professional-forecasters/2026/survey-writeup-dec-2026-web.pdf).
- MAS, [Advance Release Calendar](https://www.mas.gov.sg/monetary-policy/advance-release-calendar) (January 2027 statement "NLT 29 Jan 2027").
- Economist views (secondary reports): [Longbridge](https://longbridge.com/en/news/301834554) (14 Oct 2026) and [FF News on OCBC](https://ffnews.com/news/ocbc-report-consumer-price-index-cpi-23-nov-df5b8650) (25 Nov 2026).
