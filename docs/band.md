# Band inference

MAS does not publish the slope, width or centre of the S$NEER policy band. Its statements only say how
each was changed ("increase slightly", "re-centre at the prevailing level", "widen slightly"). This step turns
that wording and the weekly S$NEER into an estimated band. **Every slope, mid-point, width and position
below is an ESTIMATE.**

## Model

Let $m_t$ be the log mid-point and $g(u)$ the annual slope (log points per year). Between re-centrings,

```math
m_t = L_s + \int_{A_s}^{t} g(u)\,du,
```

where $A_s$ is the date of the last re-centring and $L_s$ the mid-point set then.

**Anchors.** When MAS re-centres "at the prevailing level of the S$NEER", $L_s$ is observed. It is taken as
the daily basket proxy on the business day before the announcement, chain-linked to the last weekly MAS print
([`proxy.py`](../src/sneer/proxy.py)); MAS releases the statement before the noon fix. The proxy is used from
2006 onward; Jan 2002 and Jul 2003 use the last weekly print. In Apr 2011 MAS re-centred "to below the
prevailing level", so that mid-point is a free parameter.

**Slope path.** MAS's wording is mapped to a small parameter vector $\theta$:

| MAS wording | Effect on $g$ |
|---|---|
| "Set at 0%" | $g = 0$, known exactly |
| "increase / reduce slightly" | $g \pm \delta$, one common step size |
| "increase very slightly" | $g + \delta/2$ (assumption) |
| unqualified "increase" / "reduce" (Apr 2004, Apr 2010, Oct 2011, Jan 2015) | $g$ jumps to a new free level |
| "–" (unchanged) | $g$ unchanged |

With this mapping $m_t$ is linear in $\theta$, so it is fitted by least squares to the weekly $\ln S_t$,
subject to the directions MAS stated: each unqualified "increase" ("reduce") must raise (lower) the slope, the
Apr 2011 re-centring must move the mid up from the path it replaces, and it must stay below the prevailing
level, each by at least 1bp ([`direction_constraints`](../src/sneer/band.py)). Without these limits the plain
fit had the Jan 2015 "reduce" raising the slope (1.61% to 1.63%) and the Apr 2011 "re-centre upwards" moving
the mid down. With them, the Jan 2015 slope stops at 1bp below the one before it and the Apr 2011 mid at
1bp above the old path. Agreement with MAS's wording (48/55), weeks outside the band and the latest position
are unchanged. Each
weekly print is timed at mid-week, since it is a Mon–Fri average, and weeks that contain a decision are left
out of the fit. The model starts at the Jan 2002 re-centring.

**Position in band.**

```math
\text{pos}_t = \frac{\ln S_t - m_t}{\tfrac12\,\text{width}_t}, \qquad -1 = \text{floor},\; +1 = \text{ceiling}.
```

## Identification: the step size $\delta$

Least squares assumes the S$NEER's deviation from the mid averages zero. MAS, however, often leaves the S$NEER
in one half of the band for years: "upper half" appears in almost every statement since 2021. Least squares
then tilts the mid toward the S$NEER, which here pushes $\delta$ up to 0.714pp. The choice matters: over
Oct 2022 – Nov 2026 the mid-point moves by about 2% between $\delta = 0.5$ and $0.714$, which is a whole
half-band.

So $\delta$ is fixed at the market convention of **0.50pp**. Two kinds of evidence the fit does not use narrow
the range but **do not pin $\delta$ down** ([`band_delta_scan`](../output/tables/band_delta_scan.md)):

| $\delta$ (pp) | MAS wording agrees | weeks outside band | latest pos |
|---|---|---|---|
| 0.40 | 48/55 | 11.1% | 1.20 |
| 0.45 | 48/55 | 5.4% | 0.96 |
| **0.50** | **48/55** | **1.4%** | **0.72** |
| 0.60 | 48/55 | 1.5% | 0.23 |
| 0.714 (free least squares) | 44/55 | 1.5% | −0.32 |

1. **MAS's own description.** 51 of the 59 statements after Jan 2002 say where the S$NEER has been
   ("upper half", "close to the top", "slightly below the mid-point"), giving 55 labels. These were
   **hand-coded by the author** from the statement text
   ([`data/mas_band_position_statements.csv`](../data/mas_band_position_statements.csv), with MAS's sentences
   stored next to each label). A mechanical check confirms that every label's stored sentence contains the
   matching phrase (55/55, `labels_supported_by_mas_text` in
   [`band_summary.json`](../output/tables/band_summary.json)). Whether a sentence describes the whole period
   or the latest weeks is still a judgement, and no independent reader has checked the labels. Each is compared with the estimated pos_t over the period since
   the previous decision, or over the two weeks before the statement. Rules: upper means pos > 0, lower
   means pos < 0, top means pos > 0.5, and mid means |pos| < 0.5. Agreement falls once $\delta$ goes above
   0.65pp. With the free least-squares $\delta$, the S$NEER would now be in the lower half; MAS says
   "upper half" (Oct 2026 MPS).
2. **Band consistency.** If $`\delta \le 0.45`$pp, the S$NEER spends 5–14% of weeks outside a ±2% band.
   MAS says it manages the S$NEER within the band, and at 0.50pp that share drops to 1.4%.

Together the checks count clearly against $`\delta \le 0.45`$pp and more weakly against $`\delta \ge 0.70`$pp,
where agreement slips from 48/55 to 45/55 (0.70pp) and 44/55 (0.80pp). They are informal checks
on hand-coded labels, not statistical tests, so they narrow the range rather than rule values out. **Within
0.50–0.60pp both are flat**
(48/55 agreement, 1.4–1.5% of weeks outside), so choosing 0.50pp inside that range is a convention, not an
estimate. It matters: the latest pos is +0.72 at 0.50pp but +0.23 at 0.60pp, about 1.5% rather than 0.5% below
the ceiling. The tracker reports this sensitivity next to every reading
([`tracker_delta_sensitivity`](../output/tables/tracker_delta_sensitivity.md)).

For a wider stress test, the uncertainty bands also include values outside the central range. They draw $\delta$ from 0.45–0.65pp. The implied current slope is **1.25% p.a.**
(1.17–1.57% at the 10th–90th percentiles).

## Width

With the mid-point fixed, the spread of the S$NEER around it shows the band edges
([`band_width_envelope`](../output/tables/band_width_envelope.md)):

| Deviation from estimated mid (%) | min | 1st pct | 99th pct | max | outside ±2% |
|---|---|---|---|---|---|
| Base band, 1,165 weeks | −2.22 | −1.86 | +1.89 | +2.06 | 0.43% |
| Wide band, Oct 2010 – Apr 2012, 75 weeks | −3.91 | −3.62 | +1.87 | +1.88 | 20% |

In base-band periods the envelope matches the commonly cited **±2%**, which is used throughout. Two caveats
apply. An envelope tends to understate the true edge, because MAS intervenes before the edge is reached
(target-zone logic). And ±2% is partly built into the check, because δ was chosen with ±2% in mind. For the
"widen slightly" period (Oct 2010 – Apr 2012) the band is assumed to be 0.5pp wider on each side. That period
fits poorly; see Limitations.

## Uncertainty for pos_t

1,000 draws, each combining:

1. $`\delta \sim U(0.45, 0.65)`$pp;
2. the free slope and mid levels re-estimated on a moving-block bootstrap of the weekly residuals (26-week
   blocks, to keep the autocorrelation);
3. measurement error on each anchor: σ = 0.15% for the daily proxy, 0.30% for a weekly print;
4. a half-width drawn from U(1.5%, 2.5%).

The chart shows 80% and 95% ranges.

![position](../output/figures/band_position.png)

## Latest reading (week ending 27 Nov 2026, all ESTIMATES)

| | |
|---|---|
| S$NEER (MAS) | 142.05 |
| Estimated mid-point | 140.03 (S$NEER +1.43% above) |
| pos_t | **+0.72**; 80% range 0.08 to 0.90; 95% range −0.03 to 1.11 |
| Room to ceiling / floor | 0.57% / 3.43% |
| Slope | 1.25% p.a. |

This matches MAS's own description in Oct 2026: "strengthened modestly within the upper half".

## Episodes

![history](../output/figures/band_history.png)

![episodes](../output/figures/band_episodes.png)

* **GFC.** Slope cut to 0% in Oct 2008. The S$NEER traded in the lower half until the Apr 2009 re-centring
  down, which MAS described as "largely fluctuated in the lower half".
* **2015–16.** The Jan 2015 off-cycle cut, the Oct 2015 cut and 0% from Apr 2016. The S$NEER is in the lower
  half for most of 2015, in line with MAS's wording.
* **2020.** In Mar 2020 MAS set the slope to 0% and re-centred down to the prevailing level, after the S$NEER
  fell from near the top.
* **2021–22.** Five tightenings: Oct 2021, Jan 2022 (off-cycle), Apr 2022 (slope up and re-centre), Jul 2022
  (off-cycle re-centre) and Oct 2022 (re-centre). Each re-centring put the mid at the S$NEER, which had
  reached the top of the band ("close to the top", Apr and Oct 2022).
* **2025.** Two slight easings. The S$NEER stays in the upper half.
* **2026.** Tightenings in Apr and Jul, then a hold in Oct, with the S$NEER in the upper half throughout.

## Limitations

* **2010–12 fits poorly.** The unqualified "increase" of Apr 2010 is estimated at about 4.2% p.a., which is
  implausibly steep. The S$NEER then falls up to 3.9% below the estimated mid in late 2011. In that period
  least squares chases a strong rally (Apr 2010 – Apr 2011) inside a short anchored segment. Treat 2010–12 as
  poorly identified.
* **2016–2020 has no anchor.** The mid-point from the Apr 2011 free level is carried forward nine years
  without an observed re-centring. Five of the seven disagreements with MAS's wording fall in 2016–17 and on
  30 Mar 2020: MAS said "slightly below the mid-point", the model says −0.88. This suggests the estimated mid
  is too high in that period by roughly 1%.
* **Assumed sizes.** "Very slightly" = δ/2, "widen slightly" = +0.5pp, and one δ for all years are
  assumptions, not estimates.
* **Weekly averages.** The S$NEER is a weekly average, so intra-week moves toward the edges are smoothed out,
  and anchors carry the error of the daily proxy.
* **MAS discretion.** MAS can intervene, re-centre or change the width at any time. A position near ±1 is a
  signal about where MAS may act, not a mechanical limit.
