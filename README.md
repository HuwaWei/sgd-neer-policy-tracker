# S$NEER Policy-Band Tracker

[![tests](https://github.com/HuwaWei/sgd-neer-policy-tracker/actions/workflows/tests.yml/badge.svg)](https://github.com/HuwaWei/sgd-neer-policy-tracker/actions/workflows/tests.yml)

The Monetary Authority of Singapore (MAS) steers the trade-weighted Singapore dollar (S$NEER) inside a band whose
slope, width and centre it does not publish. This project estimates a proxy for the basket from MAS's own data, estimates the band from MAS's policy
wording, and tracks daily where the S$NEER sits in it.

**Everything about the band (mid-point, edges, slope, position) is an ESTIMATE**, labelled as such in every
table and chart.

> **Disclaimer.** This is independent research for information only. It is not investment advice, a
> recommendation or an offer to trade. MAS does not publish its basket or band, and nothing here is endorsed
> by MAS. Figures are as of the dates shown and the research notes remain dated. A refresh changes the generated files only.

## What I found

* **The basket tracks MAS's index closely.** A 14-currency proxy tracks MAS's weekly S$NEER with a root mean squared
  error (RMSE) of **0.061% over 934 weeks**, with MAS's publication lag simulated at ten days. In a stricter test, where
  a month of prints arrives together, as MAS's feed suggests, the error is 0.073%. Both use the same week's exchange
  rates, so this is a nowcast, not a forecast.
* **The inferred band matches 48 of 55 descriptions in MAS statements (in-sample).** The descriptions say where the
  S$NEER was. I hand-coded them from 51 statements, and they also helped choose the step range.
* **In USD/SGD terms, the band on 8 December 2026 had its ceiling at 1.2874, its mid-point at 1.3134 and its floor at
  1.3399**, with the other currencies held fixed against the US dollar. At about 1.287, the S$NEER would press the ceiling.
  The [January policy preview](docs/mas_preview_2027-01.md) sets out what that means for MAS's decision.
* **The band is much less certain than the basket.** Those levels assume MAS's "slight" step is 0.50 percentage points a
  year, which leaves 0.50% of room to the ceiling. The room is 1.48% at 0.60pp and 1.96% at 0.65pp. All three fit MAS's
  wording equally well. I would not position for a reversal on the first reading alone.

Go to: [January policy preview](docs/mas_preview_2027-01.md) · [Weekly error checks](output/tables/tracker_proxy_check.csv) · [Slope sensitivity](output/tables/tracker_delta_sensitivity.csv)

## Dated study (8 Dec 2026)

![tracker](output/figures/tracker_daily.png)

| | |
|---|---|
| Last MAS weekly print | 142.05 (week ending 27 Nov 2026) |
| Daily S$NEER proxy, 8 Dec 2026 | 142.21 (+0.06% over 1 week, +0.19% over 1 month) |
| Estimated mid-point | 140.10 |
| Position in band, pos_t (ESTIMATE) | **+0.75**, 80% range +0.11 to +0.94 |
| Distance to ceiling / floor (ESTIMATE) | **0.50% / 3.50%** at the reference step of 0.50pp |
| USD/SGD at the ceiling / mid-point / floor (ESTIMATE) | **1.2874 / 1.3134 / 1.3399** |
| Slope (ESTIMATE) | 1.25% a year |
| **Sensitivity at 0.60pp** | pos_t +0.26, ceiling 1.48% away, at USD/SGD 1.2748 (ESTIMATE) |
| Next MAS statement | no later than 29 Jan 2027 |

At 0.65pp, estimated position is just +0.02, close to the mid-point. All three assumptions match 48 of 55 descriptions. October’s language concerns a previous period. It cannot verify December’s position. See the [step sensitivity](output/tables/tracker_delta_sensitivity.md) and [generated reading](output/tables/tracker_summary.md).

### USD/SGD scenarios and the January 2027 call

Using the **same noon fix** as the proxy on 8 December and holding the other currencies fixed against USD, the estimated S$NEER ceiling, centre and floor map to **1.2874, 1.3134 and 1.3399** at the reference 0.50pp step. At 0.60pp they are **1.2748, 1.3006 and 1.3269**. If USD alone strengthens while SGD stays fixed against all non-USD currencies, S$NEER falls by about 23.5% of the USD/SGD log rise. [These levels](output/tables/band_usdsgd.md) change with cross rates.

**Call for MAS's January 2027 statement: hold, about 75% (my judgement, 17 December).** MAS tightened twice earlier in
2026, and the reference estimate puts the S$NEER in the upper half. The case against is 6% growth and MAS's expected
pick-up in core in Q1 2027. *Update, 30 December:* core inflation rose to 1.9% in November from 1.5% in October, which
weakens the case for a hold but is below the 2.0% that would change my view. The odds predate that release. In MAS's December 2026 survey of professional
forecasters, 89.5% expect no change and 10.5% a steeper slope. Full preview, with what would make me
wrong: [docs/mas_preview_2027-01.md](docs/mas_preview_2027-01.md).

## Headline results

**1. The basket.** Weights estimated on a rolling three-year window track MAS's weekly S$NEER out of sample
(Jan 2009 – Nov 2026). Taking every week in turn, the error is **0.061% over 934 weeks** with MAS's publication lag
simulated: a print counts, for the anchor and for the weights, only from ten days after its week, so the anchor is two weeks
old. With a one-week-old anchor the error is 0.053% (935 weeks). With a month of prints released together, the anchor is on
average about 24 days old and the error is **0.073%**. The calculation uses the same week’s exchange rates to nowcast the index.
The last of the 72 estimation blocks has only 12 weeks. This leaves 72 observations at week 1 and
71 at week 13.

| Basket | $R^2$, weekly changes (935 weeks) | Week 1 RMSE (n=72) | max abs 1 week | Week 13 RMSE (n=71) | max abs 13 weeks |
|---|---|---|---|---|---|
| Rolling, weekly changes (used by the tracker) | 0.954 | 0.050% | 0.12% | 0.106% | 0.39% |
| Rolling, levels | 0.954 | 0.053% | 0.17% | 0.106% | 0.33% |
| Prior-year trade weights | 0.870 | 0.092% | 0.36% | 0.279% | 0.79% |

The in-sample levels $R^2$ of 0.9996 is not a headline: the Durbin–Watson is 0.15, and baskets of pure
random walks reach a median levels $R^2$ of 0.905 against the S$NEER. So the test that counts is changes,
out of sample. Trade weights miss most on TWD: 13.9% of 2025 goods trade with the markets grouped under the 14 currencies, but an estimated weight of
2.5–4.6% depending on the fit. ([basket.md](docs/basket.md))

**2. The band.** MAS's statements say how slope, width and centre changed, not their values. Turning that
wording into parameters and fitting it to the weekly S$NEER gives the band below. Two checks are not part of
the least-squares fit, though they were used to choose the range of step sizes: the band agrees with MAS's own description of where the S$NEER was in 48 of 55 cases (labels
hand-coded by the author from the statement sentences, which are stored with each label), and 1.4% of weeks
fall outside it. Neither check separates a 0.50pp from a 0.60pp step size, which moves the dated reading a
lot (see the dated study). ([band.md](docs/band.md))

![band history](output/figures/band_history.png)

**3. Around decisions.** The basket rose an average 0.42% on tightening days and 0.67% through day 20, mostly
through re-centrings up (+0.75% on the day, n=6); slope-only tightenings averaged about +0.2% (n=9). Slope-only
easings barely move it on the day (−0.04%, n=8; +0.05%, n=7, counting only decisions from the first rolling
fit in 2009), and holds barely move it. Samples are small and there is no
consensus data, so expected and surprise moves cannot be separated. ([tracker.md](docs/tracker.md))

**4. Rates.** For nine matched observations from 23 November to 4 December, the three-month SGD proxy averaged 1.56% assuming a flat USD rate at overnight SOFR (the US secured overnight rate). Overnight SORA averaged 1.50%. Over 251 months the estimated slope coefficient for SORA minus EFFR (the effective federal funds rate) was −0.12 (calendar-month HAC, or autocorrelation-robust, standard error 0.17). With EFFR at least 0.5%, the estimate was −0.43 (0.19). This comparison is exploratory because I selected the cutoff after inspecting the data. [Rates analysis](docs/rates.md)

## Methodology

**Data alignment.** MAS's S$NEER $S_t$ is the **average for the week ending Friday** $t$. MAS gives no release calendar for it, so the simulated vintages assume one: ten calendar days after each week, or a month of prints together.
Bilateral rates $e_{i,d}$ (units of currency $i$ per S\$, so a rise is SGD appreciation) are
MAS's daily noon fixes. Each weekly regressor is the Mon–Fri mean of $\ln e_{i,d}$, never a Friday spot rate.

**Basket.** Weights on the simplex, by constrained least squares on weekly log changes (and on levels for
comparison):

```math
\Delta \ln S_t = \sum_{i=1}^{N} w_i\, \Delta \ln e_{i,t} + u_t, \qquad \sum_i w_i = 1,\; w_i \ge 0 .
```

Out of sample, the weights fitted through the anchor week $T$ give
$`\widehat{\ln S}_{T+h} = \ln S_T + \sum_i w_i (\ln e_{i,T+h} - \ln e_{i,T})`$.

**Band.** The log mid-point is piecewise linear, re-anchored at each re-centring:

```math
m_t = L_s + \int_{A_s}^{t} g(u)\,du, \qquad \text{pos}_t = \frac{\ln S_t - m_t}{\tfrac12\,\text{width}_t} \in [-1, 1] \text{ inside the band}.
```

"Re-centre at the prevailing level" fixes $L_s$ at the observed S$NEER. "Set at 0%" sets $g = 0$.
"Increase slightly" adds one common step $\delta$, and an unqualified "increase" frees a new level. The rest
is fitted by least squares, subject to the directions MAS stated (an unqualified "reduce" must lower the slope, a re-centring "upwards" must raise the mid). $\delta$ is fixed at the 0.5pp market convention rather than freely estimated
(estimated: 0.714pp), because least squares pulls the mid toward an S$NEER that has sat in the upper half of the band for years.
Two checks the fit does not use (MAS's band-position wording, and the share of weeks outside ±2%) count against
$`\delta \le 0.45`$pp (5.4% of weeks outside the band, against 1.4% at 0.50pp) and, more weakly, against
$`\delta \ge 0.70`$pp (45/55 labels agree at 0.70pp and 44/55 at 0.80pp, against 48/55 at 0.50–0.65pp). They
are informal checks, not tests, and cannot separate 0.50 from 0.65pp, so 0.5pp is a convention. The half-width is ±2%, checked against the envelope of
deviations. The uncertainty in pos_t comes from 1,000 draws over $\delta$, a block bootstrap of the slope
levels, anchor error and the half-width.

**Daily proxy.** Between prints, the basket's daily moves are chain-linked to the last weekly print $w^*$,
relative to that week's average:

```math
\ln \hat S_d = \ln S_{w^*} + \sum_i w_{i,d}\big(\ln e_{i,d} - \bar\ell_{i,w^*}\big).
```

Out of sample, its weekly mean misses MAS's print by 0.061% RMSE (934 weeks, 2009–2026) with the ten-day publication lag
simulated. The figure is 0.053% when anchored on the print one week back, and 0.073% under monthly releases.

**Rates.** Interest parity against the basket gives $i^{SGD} - i^{USD} \approx -g + (i^{*} - i^{USD}) + \rho$.
Covered parity gives $`r^{SGD} = [\tfrac{F}{S}(1 + r^{USD} d/360) - 1]\,365/d`$ from US\$/S\$ swap points.

## Limitations

* **MAS's basket, band and interventions are confidential.** Weights and band parameters are inferred and can
  be wrong in ways the fit cannot reveal.
* **Spurious levels fit.** All series are near random walks. Inference uses changes and out-of-sample
  tests, and a random-walk placebo calibrates the levels $R^2$.
* **2010–12 is poorly identified.** The unqualified "increase" of Apr 2010 is estimated at 4.23% a year,
  and the S$NEER falls 3.9% below the estimated mid in late 2011. **There is no fresh anchor between April 2011 and March 2020.**
  Five of seven disagreements with MAS wording occur in 2016–17 or just before the March 2020 re-centring.
  They suggest the estimated mid may be too high. The wording alone cannot quantify the error.
* **Scenario assumptions.** "very slightly" = $\delta/2$, "widen slightly" = +0.5pp, one $\delta$ for
  all years, and ±2% width.
* **The tracker assumes policy is unchanged since the last statement.** An off-cycle move invalidates the
  band until the statement is parsed.
* **Event study and rates are correlations on small samples, and the rates sample cuts are exploratory.** With no consensus data, expected and
  surprise moves can't be separated. Rates are compared with USD only, not a basket of foreign rates. MAS
  publishes only the last 10 swap-point fixes, so that history starts in Nov 2026.

## How to run

Tested with Python 3.13. Package versions are pinned in `requirements.txt`.

```bash
python3 -m pip install -r requirements.txt
make test
make snapshot            # download and hash-check the 24 historical FX files, rebuild 8 Dec
make track OFFLINE=1     # repeat with the cached files
```

`make snapshot` retrieves the missing FX inputs from the MAS Financial Database, trims 2026 at 8 December and checks the dated manifest. For the separate swap check it reuses the [archived estimates](data/cip_estimates_2026-12-04.csv) if the raw private archive is absent. The latest-ten feed cannot recover historical quotes. The dated weekly print ends 27 November and the complete monthly sample ends November. The analysis is a historical snapshot.

For a new vintage use a separate checkout. Run `make download` once, then `make all` to test and rebuild. Use `make track` for subsequent updates. These depend on the live MAS, SingStat and New York Fed services. They update the raw cache and manifest. If a source is unavailable, retry the full update before using the results. MAS appears to add S$NEER prints about once a month, so a live reading often rests on a print several weeks old. The hand-coded wording and research notes have to be reviewed separately when new statements arrive. The tracker regenerates the [tables](output/tables) and [charts](output/figures), including the aligned USD/SGD translation. Pass `PY=path/to/python` to select an interpreter.

## Data

| Series | Source | Frequency | Coverage |
|---|---|---|---|
| S$NEER index (Jan 1999 = 100) | [MAS statistics](https://www.mas.gov.sg/statistics/exchange-rates/s$neer) | weekly **average**, week ending Friday, apparently released monthly | Jan 1999 – latest |
| SGD bilateral rates, 21 currencies | [MAS Financial Database](https://eservices.mas.gov.sg/Statistics/msb/ExchangeRates.aspx) | daily, interbank mid around noon SGT | 2003 – latest (INR from 2006; CAD, QAR, SAR, AED, VND from 2008) |
| Policy decisions (slope, width, centre) | [MAS past monetary policy decisions](https://www.mas.gov.sg/monetary-policy/past-monetary-policy-decisions) | per statement | Feb 2001 – latest → [`data/mas_policy_decisions.csv`](data/mas_policy_decisions.csv) |
| Band-position wording | MAS Monetary Policy Statements, hand-coded | per statement | 2002 – latest → [`data/mas_band_position_statements.csv`](data/mas_band_position_statements.csv) |
| SORA | [MAS domestic interest rates](https://eservices.mas.gov.sg/Statistics/dir/DomesticInterestRates.aspx) | daily | Jul 2005 – latest |
| EFFR, SOFR | [New York Fed](https://www.newyorkfed.org/markets/reference-rates) (FRED was unreachable) | daily | EFFR Jul 2000, SOFR Apr 2018 – latest |
| US$/S$ forward swap points | [MAS](https://www.mas.gov.sg/statistics/exchange-rates/swap-points) | daily fixes | only the latest 10 are published; archived from 23 Nov 2026 |
| Merchandise trade by market | SingStat Table Builder M451491 / M451521 (Enterprise Singapore) | monthly, S$ million | Jan 2003 – latest |

The latest download of each source is logged in [`data/raw/MANIFEST.csv`](data/raw/MANIFEST.csv) with URL, UTC timestamp, size
and SHA-256, so a fresh download can be checked byte for byte against the files behind these results.

**Data rights.** MAS's datasets (S$NEER, SORA) are used under MAS's
[Terms of Use](https://www.mas.gov.sg/terms-of-use), with attribution to MAS; NY Fed and SingStat data are
public with attribution. MAS's daily FX rates (from Refinitiv) and swap points (from Bloomberg) are third-party
data that MAS's licence does not extend to, so the current tables omit the raw daily quotes:
`make download` fetches them from MAS for your own use. Policy-statement excerpts are short quotations, with
dates, from MAS's published statements.

## Layout

```
src/sneer/      download, parse, basket, band, proxy, tracker, rates, usdsgd (+ *_report.py for tables and charts)
docs/           basket.md, band.md, tracker.md, rates.md: full methodology, results and limitations
                mas_preview_2027-01.md: the January 2027 policy call
data/           raw downloads + manifest, MAS decision history, hand-coded band-position wording
output/         tables (md/csv/json) and figures, generated by `make all` including USD/SGD estimates
tests/          pytest, including hand-checked toy examples
```
