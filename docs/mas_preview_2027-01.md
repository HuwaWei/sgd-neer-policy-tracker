# MAS January 2027 preview: a hold, with the S\$ already in the upper half

*Written 13 Dec 2026; last updated 17 Dec 2026. MAS's statement is due no later than 29 Jan 2027.*
*Independent research for information only, not investment advice. The band is an ESTIMATE (see [band.md](band.md)).*

## The call

**MAS holds in January: slope, width and centre unchanged.** I put the odds at about 75% hold and 25% a
slight slope increase. Those odds are my judgement, not a model output.

| | Level on 8 Dec 2026 (ESTIMATE) |
|---|---|
| S$NEER proxy | 142.21 (tracker summary date) |
| Position in band | +0.75 at the central 0.50pp step size (+0.26 at 0.60pp) |
| Room to the ceiling | 0.50% (1.48% at 0.60pp) |
| USD/SGD at the ceiling / mid / floor | **1.2869 / 1.3129 / 1.3394** (0.60pp: 1.2744 / 1.3002 / 1.3264) |
| Same edges on 29 Jan 2027, same cross rates | 1.2846 / 1.3106 / 1.3371 (0.60pp: 1.2717 / 1.2974 / 1.3236) |
| USD/SGD input, 8 Dec | 1.2934 (daily close) |

The USD/SGD levels hold every other basket currency fixed against the US dollar, so the S$NEER and S\$/USD move
one for one ([`usdsgd.py`](../src/sneer/usdsgd.py)). If the US dollar moves by x% against every other basket
currency while the S\$ holds its value against them, USD/SGD moves by x% but the S$NEER moves by only about
0.235x, the US dollar's 23.5% weight in the latest basket. So these are a reading at one set of crosses, not
levels MAS defends. The proxy is built from MAS's daily fixes and the USD/SGD input is a daily close, so the two
are a few hours apart.

## Why a hold

- **Core inflation fell to 1.5% year on year in October**, from 2.0% in September. That is one month's print;
  MAS's 1.5–2.0% forecast is for the 2026 average, and forecasters' median for that average is now 1.7%
  (survey below), inside MAS's range. Headline CPI was 1.9%. Services and electricity & gas both pulled core down: airfares and
  healthcare costs rose more slowly, and the regulated electricity tariff was lower in October than in
  September (MAS and the Ministry of Energy, Trade and Industry, METI, 23 Nov 2026).
- **MAS has already tightened twice this year**, in April (slope up "slightly") and July ("very slightly"),
  and held in October. Its October statement says the current band "will allow the S$NEER to continue to
  strengthen and lean against the anticipated near-term rise in imported inflation".
- **The S\$ is already in the upper half.** At the central estimate the S$NEER is about three quarters of the
  way from the mid-point to the ceiling, which delivers the tightening MAS wants without a new move.
- **Most of the Street expects a hold.** After October, Maybank, OCBC and JPMorgan expected a hold, and UOB
  put the odds of a January slope increase at 30% (14 Oct 2026). OCBC repeated the hold call after the
  October CPI (25 Nov 2026).
- **MAS's own survey points the same way.** In the December 2026 Survey of Professional Forecasters (sent out
  on 24 Nov), 89.5% of respondents expect no change in January and 10.5% expect a steeper slope, against
  94.7% and 5.3% in September. None expects a change to the band's width or centre. The median forecast for
  2026 core inflation fell to 1.7%, from 1.9%.

## What argues for a tightening

- **Growth is strong.** Q3 GDP grew 6.1% year on year and the 2026 forecast is about 6.0%, with 2.5–4.5% in
  2027 (METI, 24 Nov 2026). MAS expects the positive output gap to narrow through 2027 (14 Oct 2026).
- **MAS expects core to pick up in Q1 2027** before easing more clearly from mid-2027, and says the risks to
  inflation "remain tilted to the upside" (23 Nov 2026). Its 2027 forecast for core is 1.5–2.5%.
- **HSBC expects a slope increase in January**, to 1.5% (14 Oct 2026). On this project's estimate of the
  current slope (1.25%), that is a "very slight" step of δ/2 = 0.25pp. A "slight" step (δ = 0.50pp) would
  take the slope to 1.75%. MAS does not publish the slope, so HSBC may start from a different estimate.

## What each outcome means for the S\$

- **Hold:** holds barely move the S$NEER on the day in this project's event study
  ([tracker.md](tracker.md)). With only about 0.5% to the ceiling at the central estimate, there is little room
  for further S\$ outperformance against the basket, so USD/SGD then follows the US dollar's broad direction.
- **Slight slope increase:** slope-only tightenings lifted the S$NEER by about 0.2% on the day (n = 9). At fixed
  crosses that is USD/SGD about 0.2% lower, around 1.291 from 1.2934 on 8 Dec, and a ceiling path rising
  0.50pp a year faster (0.25pp for a "very slight" step).

## What would make me wrong

- November or December core CPI (due late December and late January) back above 2.0% and rising.
- The S$NEER pressing against the ceiling: below about **1.287** in USD/SGD at the 8 Dec crosses (central
  estimate; about 1.274 at 0.60pp). MAS would then have to decide whether to re-centre the band, which a hold call does not cover.

## How to reproduce

```bash
PYTHONPATH=src python3 -m sneer usdsgd --rate 1.29335 --asof 2026-12-08 --forward-to 2027-01-29
```

This reads `output/tables/tracker_summary.json` (8 Dec 2026) and writes
[`band_usdsgd.md`](../output/tables/band_usdsgd.md) and `band_usdsgd.json`. The reading is on the summary's own
date, so no basket move is needed and every band figure above comes from the committed summary and one
USD/SGD rate. The rate is the 8 Dec 2026 daily close from Twelve Data (retrieved 16 Dec 2026); the quote itself
is not redistributed here. Substitute any other 8 Dec USD/SGD rate and the edges move in proportion.
Running `make track` refreshes the tracker summary; run `usdsgd` again with a rate for the new summary date.

**Sources.**
- MAS, [Monetary Policy Statement, 14 Oct 2026](https://www.mas.gov.sg/news/monetary-policy-statements/2026/mas-monetary-policy-statement-14oct26), and earlier 2026 statements listed in [`mas_policy_decisions.csv`](../data/mas_policy_decisions.csv).
- MAS and METI, [Consumer Price Developments in October 2026](https://www.mas.gov.sg/news/consumer-price-developments/2026/consumer-price-developments-in-october-2026) (23 Nov 2026).
- METI via SingStat, [Performance of the Singapore economy, 3Q 2026](https://www.singstat.gov.sg/news/performance-of-singapore-economy-3q2026) (24 Nov 2026).
- MAS, [Survey of Professional Forecasters, December 2026](https://www.mas.gov.sg/-/media/mas-media-library/monetary-policy/mas-survey-of-professional-forecasters/2026/survey-writeup-dec-2026-web.pdf).
- MAS, [Advance Release Calendar](https://www.mas.gov.sg/monetary-policy/advance-release-calendar) (January 2027 statement "NLT 29 Jan 2027").
- Economist views (secondary reports): [Longbridge](https://longbridge.com/en/news/301834554) (14 Oct 2026) and [FF News on OCBC](https://ffnews.com/news/ocbc-report-consumer-price-index-cpi-23-nov-df5b8650) (25 Nov 2026).
