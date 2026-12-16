# S$NEER Policy-Band Tracker

[![tests](https://github.com/HuwaWei/sgd-neer-policy-tracker/actions/workflows/tests.yml/badge.svg)](https://github.com/HuwaWei/sgd-neer-policy-tracker/actions/workflows/tests.yml)

MAS steers the trade-weighted Singapore dollar (S$NEER) inside a band whose slope, width and centre it does
not publish. This project estimates a proxy for the basket from MAS's own data, estimates the band from MAS's policy
wording, and tracks daily where the S$NEER sits in it.

**Everything about the band (mid-point, edges, slope, position) is an ESTIMATE**, labelled as such in every
table and chart.

> **Disclaimer.** This is independent research for information only. It is not investment advice, a
> recommendation or an offer to trade. MAS does not publish its basket or band, and nothing here is endorsed
> by MAS. Figures are as of the dates shown and are not updated unless `make track` is re-run.

## Reading the evidence

[January policy preview](docs/mas_preview_2027-01.md) · [Weekly error checks](output/tables/tracker_proxy_check.csv) · [Slope sensitivity](output/tables/tracker_delta_sensitivity.csv)

The 14-currency proxy estimates the index. Inferring the policy band is a separate problem. A low error against MAS’s weekly index cannot establish the location of an unpublished ceiling. The simulated ten-day publication lag gives 0.061% weekly root mean squared error over 934 weeks using same-week FX observations. This is a nowcast. The model agrees with 48 of 55 hand-coded descriptions from 51 MAS statements. Those descriptions helped select the slope range, so this is an in-sample consistency check.

On 8 December the estimated room to the ceiling was 0.50% under a 0.50 percentage point slope step and 1.48% under a 0.60 point step. I would be cautious about treating the first reading alone as a reason to position for a reversal.

## Latest reading (8 Dec 2026)

![tracker](output/figures/tracker_daily.png)

| | |
|---|---|
| Last MAS weekly print | 142.05 (week ending 27 Nov 2026) |
| Daily S$NEER proxy, 8 Dec 2026 | 142.21 (+0.06% over 1 week, +0.19% over 1 month) |
| Estimated mid-point | 140.10 |
| Position in band, pos_t (ESTIMATE) | **+0.75**, 80% range +0.11 to +0.94 |
| Distance to ceiling / floor (ESTIMATE) | **0.50%–1.48% / 3.50%–2.52%** for a step size of 0.50–0.60pp (central: 0.50% / 3.50%) |
| Slope (ESTIMATE) | 1.25% a year |
| **Sensitivity:** if the step size is 0.60pp, not 0.50pp | pos_t +0.26, ceiling 1.48% away (ESTIMATE) |
| Next MAS statement | no later than 29 Jan 2027 |

The S$NEER is in the upper half of the band, matching MAS's own wording in October ("strengthened modestly
within the upper half"). **How close it is to the ceiling is much less certain than the central estimate
suggests.** It hinges on the size of one "slight" slope change, $\delta$, which the data cannot pin down within
0.50–0.60pp (see Methodology). At 0.60pp the S$NEER is only about a quarter of the way from the mid-point to the ceiling, not near the top. `make track` refreshes the data and regenerates this table in
[`output/tables/tracker_summary.md`](output/tables/tracker_summary.md).

### In USD/SGD terms, and the January 2027 call

Holding the other basket currencies fixed against the US dollar, the estimated band on 8 Dec 2026 (USD/SGD
1.2934, daily close) sits at **1.2869 at the ceiling, 1.3129 at the mid-point and 1.3394 at the floor** for the central
0.50pp step size (1.2744 / 1.3002 / 1.3264 at 0.60pp). These are ESTIMATES at one set of cross rates, not
levels MAS defends. If the US dollar moves against the rest of the basket, the S$NEER moves by only about its
23.5% weight of the USD/SGD move, so the levels shift ([`band_usdsgd.md`](output/tables/band_usdsgd.md), `python -m sneer usdsgd`).

**Call for MAS's January 2027 statement: hold, about 75% (my judgement).** Core inflation fell to 1.5% in
October, MAS tightened twice earlier in 2026, and the S\$ is already in the upper half of the band. The case
against is 6% growth and MAS's expected pick-up in core in Q1 2027. In MAS's December 2026 survey of professional
forecasters, 89.5% expect no change and 10.5% a steeper slope. Full preview, with what would make me
wrong: [docs/mas_preview_2027-01.md](docs/mas_preview_2027-01.md).

## Headline results

**1. The basket.** Weights estimated on a rolling three-year window track MAS's weekly S$NEER out of sample
(Jan 2009 – Nov 2026). Taking every week in turn, anchored on the last MAS print, the error is
**0.053% with a one-week-old anchor (935 weeks) and 0.061% with a two-week-old anchor**. The second estimate covers 934 weeks.
With a simulated ten-day publication lag on the weekly prints used to fit weights, the two-week error
still rounds to 0.061%. The calculation uses the same week’s exchange rates to nowcast the index.
The last of the 72 estimation blocks has only 12 weeks. This leaves 72 observations at week 1 and
71 at week 13.

| Basket | $R^2$, weekly changes (935 weeks) | Week 1 RMSE (n=72) | max abs 1 week | Week 13 RMSE (n=71) | max abs 13 weeks |
|---|---|---|---|---|---|
| Rolling, weekly changes (used by the tracker) | 0.954 | 0.050% | 0.12% | 0.106% | 0.39% |
| Rolling, levels | 0.954 | 0.053% | 0.17% | 0.106% | 0.33% |
| Prior-year trade weights | 0.870 | 0.092% | 0.36% | 0.279% | 0.79% |

The in-sample levels $R^2$ of 0.9996 is not a headline: the Durbin–Watson is 0.15, and baskets of pure
random walks reach a median levels $R^2$ of 0.905 against the S$NEER. So the test that counts is changes,
out of sample. Trade weights miss most on TWD: 13.9% of 2025 goods trade with the 14 basket economies, but an estimated weight of
2.5–4.6% depending on the fit. ([basket.md](docs/basket.md))

**2. The band.** MAS's statements say how slope, width and centre changed, not their values. Turning that
wording into parameters and fitting it to the weekly S$NEER gives the band below. Two checks are not part of
the least-squares fit, though they were used to choose the range of step sizes: the band agrees with MAS's own description of where the S$NEER was in 48 of 55 cases (labels
hand-coded by the author from the statement sentences, which are stored with each label), and 1.4% of weeks
fall outside it. Neither check separates a 0.50pp from a 0.60pp step size, which moves the current reading a
lot (see Latest reading). ([band.md](docs/band.md))

![band history](output/figures/band_history.png)

**3. Around decisions.** Tightenings lift the S$NEER by about 0.4% on the day and 0.7% after a month, mostly
through re-centrings up (+0.75% on the day, n=6); slope-only tightenings move it about +0.2% (n=9). Slope-only
easings barely move it on the day (−0.04%, n=8; +0.05%, n=7, counting only decisions from the first rolling
fit in 2009), and holds barely move it. Samples are small and there is no
consensus data, so expected and surprise moves cannot be separated. ([tracker.md](docs/tracker.md))

**4. Rates.** From 23 Nov to 4 Dec 2026, before the Fed's 9 Dec hike, the 3M SGD rate implied by MAS's swap points (1.56% on
average) was in line with overnight SORA (1.50%), about 2.4pp below USD rates. When USD rates are off zero, SGD rates sit below USD rates by about the band slope on average. Month to
month the link is weak and **exploratory**: over the full sample there is none, and the significant −0.4 to
−0.5 coefficient appears only after cuts chosen after seeing the data (dropping zero-bound months, or
2010–12). ([rates.md](docs/rates.md))

## Methodology

**Data alignment.** MAS's S$NEER $S_t$ is the **average for the week ending Friday** $t$, published about a
week later. Bilateral rates $e_{i,d}$ (units of currency $i$ per S\$, so a rise is SGD appreciation) are
MAS's daily noon fixes. Each weekly regressor is the Mon–Fri mean of $\ln e_{i,d}$, never a Friday spot rate.

**Basket.** Weights on the simplex, by constrained least squares on weekly log changes (and on levels for
comparison):

```math
\Delta \ln S_t = \sum_{i=1}^{N} w_i\, \Delta \ln e_{i,t} + u_t, \qquad \sum_i w_i = 1,\; w_i \ge 0 .
```

Out of sample, the weights from weeks before $T$ predict
$`\widehat{\ln S}_{T+h} = \ln S_T + \sum_i w_i (\ln e_{i,T+h} - \ln e_{i,T})`$.

**Band.** The log mid-point is piecewise linear, re-anchored at each re-centring:

```math
m_t = L_s + \int_{A_s}^{t} g(u)\,du, \qquad \text{pos}_t = \frac{\ln S_t - m_t}{\tfrac12\,\text{width}_t} \in [-1, 1] \text{ inside the band}.
```

"Re-centre at the prevailing level" fixes $L_s$ at the observed S$NEER. "Set at 0%" sets $g = 0$.
"Increase slightly" adds one common step $\delta$, and an unqualified "increase" frees a new level. The rest
is fitted by least squares, subject to the directions MAS stated (an unqualified "reduce" must lower the slope, a re-centring "upwards" must raise the mid). $\delta$ is fixed at the 0.5pp market convention rather than freely estimated
(free: 0.714pp), because least squares pulls the mid toward an S$NEER that MAS keeps in the upper half for years.
Two checks the fit does not use (MAS's band-position wording, and the share of weeks outside ±2%) count against
$`\delta \le 0.45`$pp (5.4% of weeks outside the band, against 1.4% at 0.50pp) and, more weakly, against
$`\delta \ge 0.70`$pp (45/55 labels agree at 0.70pp and 44/55 at 0.80pp, against 48/55 at 0.50–0.65pp). They
are informal checks, not tests, and cannot separate 0.50 from 0.60pp, so 0.5pp is a convention. The half-width is ±2%, checked against the envelope of
deviations. The uncertainty in pos_t comes from 1,000 draws over $\delta$, a block bootstrap of the slope
levels, anchor error and the half-width.

**Daily proxy.** Between prints, the basket's daily moves are chain-linked to the last weekly print $w^*$,
relative to that week's average:

```math
\ln \hat S_d = \ln S_{w^*} + \sum_i w_{i,d}\big(\ln e_{i,d} - \bar\ell_{i,w^*}\big).
```

Out of sample, its weekly mean misses MAS's next print by 0.053% RMSE (2009–2026), or 0.061% when anchored
two prints back under the assumed publication lag.

**Rates.** Interest parity against the basket gives $i^{SGD} - i^{USD} \approx -g + (i^{*} - i^{USD}) + \rho$.
Covered parity gives $`r^{SGD} = [\tfrac{F}{S}(1 + r^{USD} d/360) - 1]\,365/d`$ from US\$/S\$ swap points.

## Limitations

* **MAS's basket, band and interventions are confidential.** Weights and band parameters are inferred and can
  be wrong in ways the fit cannot reveal.
* **Spurious levels fit.** All series are near random walks. Inference uses changes and out-of-sample
  tests, and a random-walk placebo calibrates the levels $R^2$.
* **2010–12 is poorly identified.** The unqualified "increase" of Apr 2010 is estimated at about 5% a year,
  and the S$NEER falls 3.9% below the estimated mid in late 2011. **2016–2020 has no re-centring anchor.**
  Five of the seven disagreements with MAS's wording fall there, which suggests the mid is about 1% too high.
* **Assumptions, not estimates:** "very slightly" = $\delta/2$, "widen slightly" = +0.5pp, one $\delta$ for
  all years, and ±2% width.
* **The tracker assumes policy is unchanged since the last statement.** An off-cycle move invalidates the
  band until the statement is parsed.
* **Event study and rates are correlations on small samples, and the rates sample cuts are exploratory.** With no consensus data, expected and
  surprise moves can't be separated. Rates are compared with USD only, not a basket of foreign rates. MAS
  publishes only the last 10 swap-point fixes, so that history starts in Nov 2026.

## How to run

```bash
python3 -m pip install -r requirements.txt
make download            # required first: raw files from MAS, SingStat and the New York Fed (about 5 minutes)
make all                 # tests, then every table and chart from the downloaded files
make track               # daily: fetch the latest data, rebuild, print the summary table
make track OFFLINE=1     # the same from the files already downloaded
```

Outputs go to [`output/tables`](output/tables) and [`output/figures`](output/figures). Pass
`PY=path/to/python` to use a specific interpreter.

## Data

| Series | Source | Frequency | Coverage |
|---|---|---|---|
| S$NEER index (Jan 1999 = 100) | [MAS statistics](https://www.mas.gov.sg/statistics/exchange-rates/s$neer) | weekly **average**, week ending Friday | Jan 1999 – latest |
| SGD bilateral rates, 21 currencies | [MAS Financial Database](https://eservices.mas.gov.sg/Statistics/msb/ExchangeRates.aspx) | daily, interbank mid around noon SGT | 2003 – latest (INR from 2006; CAD, QAR, SAR, AED, VND from 2008) |
| Policy decisions (slope, width, centre) | [MAS past monetary policy decisions](https://www.mas.gov.sg/monetary-policy/past-monetary-policy-decisions) | per statement | Feb 2001 – latest → [`data/mas_policy_decisions.csv`](data/mas_policy_decisions.csv) |
| Band-position wording | MAS Monetary Policy Statements, hand-coded | per statement | 2002 – latest → [`data/mas_band_position_statements.csv`](data/mas_band_position_statements.csv) |
| SORA | [MAS domestic interest rates](https://eservices.mas.gov.sg/Statistics/dir/DomesticInterestRates.aspx) | daily | Jul 2005 – latest |
| EFFR, SOFR | [New York Fed](https://www.newyorkfed.org/markets/reference-rates) (FRED was unreachable) | daily | EFFR Jul 2000, SOFR Apr 2018 – latest |
| US$/S$ forward swap points | [MAS](https://www.mas.gov.sg/statistics/exchange-rates/swap-points) | daily fixes | only the latest 10 are published; archived from 23 Nov 2026 |
| Merchandise trade by market | SingStat Table Builder M451491 / M451521 (Enterprise Singapore) | monthly, S$ million | Jan 2003 – latest |

Every download is logged in [`data/raw/MANIFEST.csv`](data/raw/MANIFEST.csv) with URL, UTC timestamp, size
and SHA-256, so a fresh download can be checked byte for byte against the files behind these results.

**Data rights.** MAS's datasets (S$NEER, SORA) are used under MAS's
[Terms of Use](https://www.mas.gov.sg/terms-of-use), with attribution to MAS; NY Fed and SingStat data are
public with attribution. MAS's daily FX rates (from Refinitiv) and swap points (from Bloomberg) are third-party
data that MAS's licence does not extend to, so **they are not redistributed in this repository**:
`make download` fetches them from MAS for your own use. Policy-statement excerpts are short quotations, with
dates, from MAS's published statements.

## Layout

```
src/sneer/      download, parse, basket, band, proxy, tracker, rates, usdsgd (+ *_report.py for tables and charts)
docs/           basket.md, band.md, tracker.md, rates.md: full methodology, results and limitations
data/           raw downloads + manifest, MAS decision history, hand-coded band-position wording
output/         tables (md/csv/json) and figures, generated by `make all` except the separate USD/SGD translation
tests/          pytest, including hand-checked toy examples
```
