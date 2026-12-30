# Basket estimate (a proxy for MAS's basket)

MAS publishes the S$NEER but not the currencies or weights in it. This step estimates them from MAS's
own bilateral SGD rates. **Every weight below is an ESTIMATE**, not MAS's basket.

## Data and alignment

* $S_t$: MAS S$NEER (Jan 1999 = 100). MAS publishes it as the **average for the week ending** Friday $t$.
* $e_{i,t}$: units of currency $i$ per S$ (the inverse of MAS's S\$-per-unit quote), so a rise in
  $e_{i,t}$ is an SGD appreciation, like a rise in $S_t$. Daily, interbank mid around noon SGT.
* To match MAS's weekly average, each regressor is the mean of the daily $\ln e_{i,d}$ over the
  Mon–Fri SG business days of the same week (at least 3 fixes). A Friday spot rate is never compared
  with a weekly average. Averaging logs instead of levels changes a weekly value by about
  $\tfrac12\sigma^2_{\text{intra-week}} \approx 10^{-6}$, which is negligible.
* Sample: 6 Jan 2006 – 27 Nov 2026, 1,091 weeks. It starts in 2006 because MAS's daily INR series begins then.

Basket: USD, EUR, CNY, MYR, JPY, TWD, KRW, IDR, THB, INR, AUD, GBP, PHP, CHF. HKD, AED, SAR and QAR
are pegged to the USD, so their weight sits inside the USD weight. Including them would make the
regressors almost perfectly collinear.

## Estimators

Levels:

```math
\ln S_t = \alpha + \sum_{i=1}^{N} w_i \ln e_{i,t} + \varepsilon_t,
\qquad \text{s.t. } \sum_i w_i = 1,\; w_i \ge 0 .
```

Weekly log changes (no intercept, since the index has no drift of its own):

```math
\Delta \ln S_t = \sum_{i=1}^{N} w_i\, \Delta \ln e_{i,t} + u_t, \qquad \text{same constraints.}
```

Both are quadratic programmes on the simplex. The intercept is concentrated out by demeaning. SLSQP
locates the set of zero weights, the weights on the remaining support are solved exactly from the
equality-constrained normal equations, and the KKT conditions are checked before the result is
accepted. Tests check the solver against hand-computed projections onto the simplex.

Two comparison baskets:

* **Trade weights.** Singapore's total merchandise trade (imports + exports, SingStat/Enterprise
  Singapore) by partner. Each year uses the previous calendar year's shares, using today’s historical series. December trade may only be published after the January reset. This is a retrospective comparator. Pegged partners are added to the USD and the euro area to the EUR. The index is
  chain-linked each January.
* **Rolling weights.** Both estimators are re-run on a 156-week window every 13 weeks.

## Out-of-sample test

Let $T$ denote the final training week. Fit weights through $T$, then anchor the following 13 weekly nowcasts on that print. This comparison assumes immediate release. The [daily check](tracker.md) also simulates publication delay.

$$\widehat{\ln S}_{T+h} = \ln S_T + \sum_i w_i \left(\ln e_{i,T+h} - \ln e_{i,T}\right), \qquad h = 1,\dots,13 .$$

Tracking error at horizon $h$ is $`100\,(\ln S_{T+h} - \widehat{\ln S}_{T+h})`$ in %. The out-of-sample
period is Jan 2009 – Nov 2026: 72 re-estimations and 935 weeks. In the table below, horizon $h$ means $h$
weeks after a re-estimation. The final block has 12 weeks, so weeks 1, 2 and 4 have 72 observations each and week 13 has 71. The second table
uses every week as the anchor, with only weights fitted on data up to that week. Both are nowcasts, not
forecasts: the exchange rates of the scored week are known.

## Results

Tables: [`output/tables/`](../output/tables). Out of sample:

| Basket | $R^2$ of weekly changes (935 weeks) | Week 1 RMSE (n=72) | max abs, 1 week | Week 13 RMSE (n=71) | max abs, 13 weeks |
|---|---|---|---|---|---|
| Rolling, weekly changes (used by the tracker) | 0.954 | 0.050% | 0.12% | 0.106% | 0.39% |
| Rolling, levels | 0.954 | 0.053% | 0.17% | 0.106% | 0.33% |
| Prior-year trade weights | 0.870 | 0.092% | 0.36% | 0.279% | 0.79% |

Every week as origin, rolling weekly-changes basket
([`basket_fit_oos_every_week`](../output/tables/basket_fit_oos_every_week.md)):

| anchor age | weeks | RMSE | max abs |
|---|---|---|---|
| 1 week | 935 | 0.053% | 0.22% |
| 2 weeks | 934 | 0.061% | 0.26% |
| 4 weeks | 932 | 0.076% | 0.31% |
| 13 weeks | 923 | 0.126% | 0.53% |

The 2-week line approximates a ten-day publication lag: the week ending 27 Nov 2026 appeared on 7 Dec. MAS seems
to release a month of weekly prints together, so the latest print can be older than that. The
[daily check](tracker.md) measures both cases.

![weights](../output/figures/basket_weights.png)

What the numbers say:

* The statistical basket tracks the S$NEER out of sample to about 0.05% a week (0.06% at a
  two-week lag, 0.07% under monthly releases), and about 0.13% with a 13-week-old anchor. Trade weights alone give errors nearly twice as large (0.092% against 0.050% with a one-week anchor). The specified goods-trade benchmark fits worse. The comparison cannot identify the actual weighting rule. MAS has said it also weighs trade competition; services
  are missing from goods trade; and the trade data are gross, re-exports included.
* **TWD is the largest gap.** Taiwan accounted for 13.9% of 2025 goods trade with the markets grouped under the 14 currencies (shares renormalised over
  the basket), mainly electronics, but its estimated weight is 2.5–4.6% depending on the fit. The fit gives more weight than trade does to EUR, JPY, AUD and GBP.
  USD is also above its trade share, by 4.5pp in the levels fit and by about 1pp in the changes fits.
  These are estimates. The likely reasons (invoicing currency, competitor weights, MAS updating weights
  with a lag) are plausible but not tested here.
* Dropping any one currency makes out-of-sample tracking worse ([`basket_drop_one`](../output/tables/basket_drop_one.md)).
  JPY, EUR, MYR and USD matter most. PHP adds almost nothing (+0.6 bp of $R^2$).
* Weights drift ([rolling chart](../output/figures/basket_rolling_weights.png)). The clearest break is
  2010–11, when USD fell from ~27% to ~20% and CNY rose from ~9% to ~15%. The CNY was effectively pegged
  to the USD from mid-2008 to June 2010, and while it was pegged the two weights cannot be separately identified.

## Why the change-based fit matters (spurious regression)

The levels regression has an in-sample $R^2$ of 0.9996, but a Durbin–Watson statistic of 0.15 on its
residuals. $`R^2 \gt \text{DW}`$ is the Granger–Newbold warning sign: the residual is highly persistent, and
common trends can inflate the levels fit. As a placebo, the actual S$NEER was regressed, with the
same constraints, on 14 **independent random walks** with each currency's weekly volatility. Over 200 draws:

| Placebo (no true relation) | 5th pct | median | 95th pct |
|---|---|---|---|
| $R^2$, levels | 0.65 | 0.905 | 0.963 |
| $R^2$, weekly changes | −0.56 | −0.49 | −0.42 |

So a levels $R^2$ around 0.9 says nothing, while unrelated series fail completely on changes. The change
$R^2$ is negative because the sum-to-one constraint forces a full-size prediction. That is why this
project leads with out-of-sample, change-based statistics.

For comparison with bank research: UOB (15 Apr 2021) reports a levels $R^2$ of 0.998 for its basket,
built on Jan 2018 – Dec 2020 data (the note does not say over which weeks it measured the fit). The same statistic from this model over that window is **0.998** (0.9983). A levels statistic alone cannot measure real-time accuracy. The
out-of-sample numbers above are the relevant ones.

## Limitations

* Weights, basket membership and stability are estimates. MAS can change its basket at any time without saying so.
* The KRW is published as S\$ per 100 KRW to 4 decimal places (tick ≈ 0.1%). This adds noise to daily
  KRW moves; weekly averaging removes most of it.
* Noon-SGT fixes may not match the time of day MAS uses; weekly averaging can reduce the timing mismatch.
* Trade weights cover goods only, with the euro area fixed at its 2026 membership for the whole sample.
