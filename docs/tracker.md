# Daily tracker

MAS publishes the S$NEER as a **weekly average** (Mon–Fri, week ending Friday), with a publication lag and no release
calendar. I test two assumptions: each print appears ten calendar days after its Friday, or MAS releases a month of
prints together. The tracker fills the gap with a daily proxy built from MAS's own noon fixes, and places it in
the estimated band from [band.md](band.md). **The mid-point, band edges, slope and position are ESTIMATES.**

For the first run use `make snapshot` for the 8 December study or `make download` for a new vintage. With an existing cache:

```bash
make track PY=python3              # download the latest MAS data, then rebuild everything
make track OFFLINE=1 PY=python3    # same, from the cached raw files
```

Outputs: [`tracker_summary.md`](../output/tables/tracker_summary.md) (also `.json`),
[`tracker_daily.png`](../output/figures/tracker_daily.png), the event-study tables and
[`event_study.png`](../output/figures/event_study.png). The daily series is written to
`data/processed/tracker_daily.csv`.

## Daily proxy

Let $`w^*`$ be the last week with a MAS print strictly before day $d$, and $`\bar{\ell}_{i,w^*}`$ the Mon–Fri mean
of $\ln e_{i}$ in that week (the same weekly average MAS uses). The proxy chain-links the basket's daily moves
to that print:

```math
\ln \hat S_d = \ln S_{w^*} + \sum_i w_{i,d}\,\big(\ln e_{i,d} - \bar{\ell}_{i,w^*}\big).
```

Subtracting the weekly mean, not the Friday fix, makes the proxy consistent with a weekly-average index: averaged
over a week it estimates that week's print. The weights $w_{i,d}$ are the rolling change-based weights from
[basket.md](basket.md) in force on day $d$ (156-week window, re-estimated every 13 weeks, back-filled before January 2009). After the last print, the basket re-estimated on the latest 156 weeks is used.

**Check against MAS prints** ([`tracker_proxy_check`](../output/tables/tracker_proxy_check.md)). The Mon–Fri mean
of the daily proxy for week $w$ uses only an earlier print and weights fixed beforehand, so comparing it with
MAS's print for $w$ is out of sample. In real time the anchor is older than $w-1$. The week ending 27 Nov 2026 appeared on 7 Dec, ten days
later, and a ten-day lag for every week makes the anchor the print for $w-2$. The evidence points to monthly
releases instead: on 30 Dec 2026 the feed still ended on 27 Nov, all its values carried the same update date
(7 Dec), and [UOB (15 Apr 2021)](https://www.uob.com.sg/web-resources/uobgroup/pdf/research/MN_210415B.pdf) says MAS
publishes the index at the beginning of each month. The last two rows assume that each calendar month's prints
appear together ten days after its last Friday:

| anchor | period | RMSE | MAE | max abs. error | bias |
|---|---|---|---|---|---|
| print for $w-1$ | 2009–2026, 934 weeks | 0.053% | 0.040% | 0.22% | −0.002% |
| print for $w-1$ | 2024–2026, 152 weeks | 0.041% | 0.032% | 0.16% | −0.001% |
| print for $w-2$ (assumed lag) | 2009–2026, 934 weeks | 0.061% | 0.047% | 0.26% | −0.005% |
| print for $w-2$ (assumed lag) | 2024–2026, 152 weeks | 0.048% | 0.037% | 0.17% | −0.003% |
| **print for $w-2$, simulated vintage, ten-day lag (headline)** | **2009–2026, 934 weeks** | **0.061%** | 0.048% | 0.26% | −0.005% |
| print for $w-2$, simulated vintage, ten-day lag | 2024–2026, 152 weeks | 0.048% | 0.037% | 0.17% | −0.003% |
| latest released print, simulated vintage, monthly releases | 2009–2026, 934 weeks | 0.073% | 0.056% | 0.33% | −0.007% |
| latest released print, simulated vintage, monthly releases | 2024–2026, 152 weeks | 0.053% | 0.040% | 0.16% | −0.008% |

The simulated vintages also use only weights fitted on released prints. With a ten-day lag that changes the RMSE by
less than 0.001pp. Under monthly releases the anchor is about 24 days old on average, and moving the release between
7 and 14 days after the last Friday gives 0.070–0.078%. Actual release times may vary, so this check cannot establish
what a dealer knew on every date. This is a nowcast, not a forecast: the weights come from earlier weeks, but the exchange rates are
those of week $w$ itself. The daily series in the chart and the event study are retrospective: they anchor on the
latest print as if it were known at the week's end, and the daily proxy before the first rolling fit (2 Jan 2009)
uses back-filled weights (flagged `weights_backfilled`). The check drops those days before scoring; that removes
the week ending 2 Jan 2009 (at most one eligible day), which is why it scores 934 weeks against the basket's 935.

That error is small next to a ±2% band: 0.07% is about 0.04 in pos_t units.

## Daily position in the band

```math
\text{pos}_d = \frac{\ln \hat S_d - m_d}{\tfrac12\,\text{width}_d},
```

with $m_d$ the estimated mid-point extended day by day at the current estimated slope. This assumes policy is
unchanged since the last statement (14 Oct 2026); an off-cycle move would break it.

The 80% range combines the 1,000 band draws from [band.md](band.md) (step size, slope and level re-estimation,
anchor error, half-width) with a proxy error drawn once per simulated path, independently of the band parameters, $`\varepsilon \sim N(0, 0.07\%^2)`$. The 0.07% is close to
the 0.073% measured under monthly releases, when the latest day can be up to about seven weeks past its anchor print. The band draws
dominate: the 80% range is about 0.8 wide, against about 0.09 from the proxy error alone.

## Reading on 8 December 2026

![tracker](../output/figures/tracker_daily.png)

| 8 Dec 2026 (study cutoff) | |
|---|---|
| Last MAS weekly print | 142.05 (week ending 27 Nov 2026) |
| S$NEER proxy | 142.21 |
| Change over 1 week / 1 month | +0.06% / +0.19% |
| Estimated mid-point | 140.10 |
| pos_t (ESTIMATE) | **+0.75**, 80% range +0.11 to +0.94 |
| Distance to ceiling / floor (ESTIMATE) | 0.50% / 3.50% |
| Slope (ESTIMATE) | 1.25% p.a. |
| Next MAS statement | no later than 29 Jan 2027 (MAS advance release calendar) |

The S$NEER is in the upper half, as MAS described in October, about a quarter of the half-band below the
estimated ceiling. Because the mid rises at about 1.25% a year, the S$NEER has to keep appreciating at that pace
just to hold its position.

## Event study around MAS decisions

For each decision from 2006 onward (51 statements, 3 of them off-cycle), business day $t = 0$ is the first
MAS fix on or after the announcement. This assumes a pre-noon announcement. Any later reaction would enter a subsequent fix. The S$NEER move is a fixed-weight basket using the weights in force the day before the decision,
so the path has no re-anchoring jumps:

```math
\Delta_h = 100 \times \sum_i w_{i}\,\big(\ln e_{i,t+h} - \ln e_{i,t-1}\big), \qquad h = -10,\dots,20.
```

Average moves ([`event_study_by_stance`](../output/tables/event_study_by_stance.md); per decision in
[`event_study_by_decision`](../output/tables/event_study_by_decision.md)):

| stance | mechanism | day 0 mean | day 0 median | to t+5 | to t+20 |
|---|---|---|---|---|---|
| Tightening | re-centring up (n=6) | +0.75% | +0.76% | +1.14% | +1.29% |
| Tightening | slope only (n=9) | +0.20% | +0.25% | +0.18% | +0.26% |
| Easing | re-centring down to the prevailing level (n=2) | +0.39% | +0.39% | +0.39% | +1.03% |
| Easing | slope only (n=8) | −0.04% | +0.11% | +0.17% | +0.10% |
| No change | (n=26) | −0.05% | −0.05% | −0.04% | −0.02% |

The two kinds of decision work differently, so they are shown apart. A re-centring moves the band itself; a
slope change only tilts it from that day on. An easing that re-centres "at the prevailing level" puts the
mid-point where the S$NEER already is, leaving roughly a half-band of room in either direction. The chart below
still pools each stance. Every group is small, and the two easing re-centrings (Apr 2009, Mar 2020) are a
sample of two.

![event study](../output/figures/event_study.png)

* **Tightenings** coincided with an average +0.4% basket move on the day (15 events) and +0.7% after a month.
  Most of that comes from re-centrings up (+0.75% on the day, +1.3% after a month); slope-only tightenings
  move it about +0.2%. The S$NEER had also risen about 0.2% in the ten days before, which looks like
  anticipation.
* **Easings** do not, on average, weaken the S$NEER on the day. Slope-only easings average −0.04% (median
  +0.11%). The basket rose on average across the two downward re-centrings. These two events cannot establish why. Some easings may also have been smaller than expected, but without consensus data that cannot be
  tested.
* **Holds** barely move it.
* pos_t jumps at re-centrings by construction: the estimated mid changes. The measured position therefore combines policy mechanics and market moves.

**What this cannot say.** The study has no matched economist consensus data, so the study
cannot split expected from surprise moves. A small move could reflect prior pricing or unrelated news.
The samples are small (10–26 events), the windows overlap other news (the GFC, Covid), and pos_t uses the band
estimated on the full sample, so it is ex post.

**From the first rolling fit only** ([`event_study_by_stance_from_2009`](../output/tables/event_study_by_stance_from_2009.md)).
The six decisions from 2006 to 2008 use weights back-filled from the first fit (2 Jan 2009), so they are not
out of sample. Without them, slope-only easings average **+0.05% on the day (n=7) instead of −0.04%**; the sign
flips, so that average is noise around zero, not evidence of a fall. Slope-only tightenings move from +0.20%
to +0.18% (n=8) and re-centrings up from +0.75% to +0.71% (n=5); the tightening conclusions hold.

## Limitations

* **Proxy, not the index.** MAS's basket and weights are confidential. The proxy is an estimate with about
  0.05–0.07% weekly error; the next MAS print replaces it.
* **Unchanged policy.** The daily mid assumes no change since the last statement. An off-cycle move (as in
  Jan 2015, Jan and Jul 2022) invalidates the band until the next statement is parsed.
* **Noon fixes.** MAS's daily rates are around noon SGT, so an afternoon move shows up the next day.
* **Band uncertainty dominates.** The range depends on the assumed step, width and anchor errors.
