# Rates link

MAS sets the path of the S$NEER, not an interest rate, so SGD short rates are an outcome rather than a policy
tool. This note asks one modest question: do SGD rates line up with the estimated band in the way interest
parity says they should? **Slope and position are ESTIMATES** from [band.md](band.md).

## The parity conditions

Uncovered interest parity against the basket, with $g$ the expected appreciation of the S$NEER:

```math
i^{SGD}_t \approx i^{*}_t - \mathbb{E}_t\big[\Delta \ln S_{t+1}\big] + \rho_t \;\approx\; i^{*}_t - g_t + \rho_t,
```

where $i^*$ is the basket-weighted foreign rate and $\rho$ a risk premium. The second step assumes the S$NEER
is expected to move with the band mid-point. Only a USD rate is used here, so the comparison is

```math
i^{SGD}_t - i^{USD}_t \;\approx\; -g_t + \underbrace{\big(i^{*}_t - i^{USD}_t\big)}_{\text{basket vs USD rates}} + \rho_t .
```

Covered interest parity turns the same gap into FX swap points. With $S$ and $F$ in S\$ per US\$, swap points
$p$ in pips ($F = S + p/10^4$), $d$ days, SGD on Act/365 and USD on Act/360:

$$\frac{F}{S} = \frac{1 + r^{SGD} d/365}{1 + r^{USD} d/360}
\quad\Longrightarrow\quad
r^{SGD} = \Big[\tfrac{F}{S}\big(1 + r^{USD} \tfrac{d}{360}\big) - 1\Big]\tfrac{365}{d}.$$

## Data

| Series | Source | Notes |
|---|---|---|
| SORA, daily | [MAS domestic interest rates](https://eservices.mas.gov.sg/Statistics/dir/DomesticInterestRates.aspx) | from Jul 2005; unsecured overnight interbank |
| EFFR, daily | [New York Fed](https://www.newyorkfed.org/markets/reference-rates/effr) | from Jul 2000; unsecured overnight, the closer match to SORA |
| SOFR, daily | [New York Fed](https://www.newyorkfed.org/markets/reference-rates/sofr) | from Apr 2018; used for the CIP check, as the USD swap market now references SOFR. Since 2022 its median gap to EFFR is −2bp |
| US$/S$ forward swap points, 1M/3M/6M | [MAS](https://www.mas.gov.sg/statistics/exchange-rates/swap-points) (Bloomberg fixings) | **only the latest 10 fixes are published** |

FRED, the usual source for EFFR and SOFR, timed out from this machine, so both come from the New York Fed,
which publishes them (FRED re-publishes the same series). MAS's swap-points feed has no history, so every
`make track` appends the latest fixes to a local archive, `data/raw/mas_swap_points_archive.csv`. It is not
committed, because the fixes are Bloomberg data. The archive starts on
23 Nov 2026. Before that, the historical CIP-implied swap points are represented by the SORA–USD rate gap they
imply.

## CIP check on the swap points MAS publishes

[`rates_cip_check`](../output/tables/rates_cip_check.md): 23 Nov – 4 Dec 2026, 9 days with both a fix and a SOFR
print. The 3M points are about −77 pips on a spot of about 1.29.

| | min | max | mean |
|---|---|---|---|
| 3M SGD rate implied by the swap points | 1.50% | 1.61% | 1.56% |
| SORA (overnight) | 1.37% | 1.64% | 1.50% |
| implied 3M SGD − USD gap | −2.45pp | −2.35pp | −2.40pp |
| SORA − SOFR (overnight) | −2.65pp | −2.30pp | −2.47pp |

The swap market prices SGD money about 2.4pp below USD, in line with the overnight gap; the two differ by 7bp
on average. Two shortcuts are involved: overnight SOFR stands in for a 3M USD rate (term SOFR is not free), and
the spot is MAS's noon rate while the points are Bloomberg fixings. 91 days is assumed for 3M.

## SGD rates against the band

![rates link](../output/figures/rates_link.png)

Monthly averages, Jan 2006 – Nov 2026 ([`rates_regression`](../output/tables/rates_regression.md)); Newey–West
standard errors with 12 lags in brackets:

| sample | months | coefficient on slope | coefficient on pos_t | R² |
|---|---|---|---|---|
| all months | 251 | −0.06 (0.14) | | 0.01 |
| all months | 251 | −0.05 (0.14) | −0.60 (0.35) | 0.09 |
| EFFR ≥ 0.5% (exploratory) | 129 | −0.43 (0.18) | | 0.19 |
| EFFR ≥ 0.5% (exploratory) | 129 | −0.42 (0.19) | −0.42 (0.51) | 0.23 |

**The 0.5% cut was chosen after seeing the data**, so the second sample is exploratory, not a test. To show how
much hangs on it, [`rates_regression_cut_sensitivity`](../output/tables/rates_regression_cut_sensitivity.md)
re-runs the slope-only regression for other cut-offs:

| months used | EFFR at least | months | coefficient on slope | t |
|---|---|---|---|---|
| all | 0% | 251 | −0.06 (0.14) | −0.5 |
| all | 0.25% | 142 | −0.50 (0.16) | −3.1 |
| all | 0.5% | 129 | −0.43 (0.18) | −2.4 |
| all | 1.0% | 121 | −0.37 (0.20) | −1.8 |
| all | 1.5% | 110 | −0.26 (0.26) | −1.0 |
| all | 2.0% | 94 | −0.14 (0.31) | −0.5 |
| excl. 2010–12 | 0% | 215 | −0.51 (0.16) | −3.3 |

The negative sign holds at every cut, but it is significant only for cut-offs up to about 0.5–1%, and it
fades as higher cuts leave fewer months. The full-sample null comes almost entirely from 2010–12: drop those
36 months, where the slope is poorly identified (about 5%), and the full sample gives −0.51 (0.16). That was
also found after looking, so treat it as a lead, not a result.

The dependent variable is SORA − EFFR in percentage points; slope is in % a year. UIP with an unchanged
basket-versus-USD term would give a slope coefficient of −1.

**What the data say.**

1. **The average level fits UIP when USD rates are off zero.** In those months SGD overnight rates averaged
   1.48pp below USD, against an average estimated slope of 1.32% a year. Over the full sample the gap averages
   only −0.77pp, because at the zero bound (grey in the chart) neither rate can fall, so the gap is pinned
   near zero whatever the slope.
2. **Month to month, the slope may explain part of the gap (exploratory).** Away from the zero bound, 1pp more
   slope goes with SGD rates about 0.4pp lower relative to USD (t ≈ 2.4). That is the right sign but well short
   of one-for-one. Over the full sample there is no relation, mainly because of the poorly identified 2010–12
   slope (about 5%, see [band.md](band.md)). Both sample choices were made after seeing the data (see above).
3. **Position in the band adds little.** A target-zone argument says that near the ceiling, expected
   appreciation is capped, so SGD rates should rise towards USD rates: a positive coefficient. The estimate is
   negative and not significant. Strong-SGD periods may coincide with inflows that push SORA down, but this
   data cannot separate the two.
4. **2025–26 is the clearest miss.** The gap reached −2.96pp (−2.46pp on average since Jan 2025) while the
   estimated slope was 0.5–1.5%. The USD-only comparison is the likely reason: the relevant foreign rate is the
   basket average, not the USD rate. If basket partners' short rates were on average well below US rates,
   $i^* - i^{USD}$ was strongly negative. **This is a hypothesis, not checked here:** the repo has no foreign
   rates other than USD, and testing it needs basket-weighted short rates for about 14 economies.

## Limitations

* USD only. A basket-weighted foreign rate would need policy or overnight rates for about 14 economies.
* Overnight rates, not term rates. SORA and EFFR are overnight. The parity conditions are about the horizon
  of the expected move, and 3M term rates are not freely available as a history.
* The swap-point history starts in Nov 2026 and grows only as `make track` runs.
* Slope and position are model estimates, so their errors (see [band.md](band.md)) bias the coefficients
  toward zero.
* Correlation only: rates, slope and position all respond to the same shocks (inflation, the global cycle).

## Related

[sgs-mgs-rates-monitor](https://github.com/HuwaWei/sgs-mgs-rates-monitor) looks at the SGS and MGS curves and
SGD–MYR relative value. Its snapshot first used the 6M SGS yield as the SGD funding rate, about 58bp above SGD
money-market rates. Since 9 Dec 2026 it uses the 20-day average of SORA, which tracked the CIP-implied 3M SGD rate
here within 4bp on average over the 9 days with swap points (23 Nov–4 Dec 2026).
