# S$NEER Policy-Band Tracker

MAS runs monetary policy through the trade-weighted Singapore dollar (S$NEER), managed inside an
undisclosed band (slope, width, centre). This project reconstructs the basket, estimates the band,
and tracks where the S$NEER sits in it.

> Status: data, basket reconstruction ([docs/basket.md](docs/basket.md)), band inference
> ([docs/band.md](docs/band.md)) and the daily tracker with an event study ([docs/tracker.md](docs/tracker.md))
> are done. All band quantities are ESTIMATES.

## Data

| Series | Source | Frequency | Coverage |
|---|---|---|---|
| S$NEER index (Jan 1999 = 100) | [MAS statistics](https://www.mas.gov.sg/statistics/exchange-rates/s$neer) | weekly **average**, week ending Friday | Jan 1999 – latest |
| SGD bilateral rates, 21 currencies | [MAS Financial Database](https://eservices.mas.gov.sg/Statistics/msb/ExchangeRates.aspx) | daily, interbank mid around noon SGT | 2003 – latest (INR from 2006; CAD, QAR, SAR, AED, VND from 2008) |
| Policy decisions (slope, width, centre) | [MAS past monetary policy decisions](https://www.mas.gov.sg/monetary-policy/past-monetary-policy-decisions) | per statement | Feb 2001 – latest → [`data/mas_policy_decisions.csv`](data/mas_policy_decisions.csv) |
| Merchandise trade by market | SingStat Table Builder M451491 / M451521 (Enterprise Singapore) | monthly, S$ million | Jan 2003 – latest |

Every download is logged in [`data/raw/MANIFEST.csv`](data/raw/MANIFEST.csv) with URL, UTC
timestamp, size and SHA-256. The daily FX files are MAS's published rates, which MAS obtains from
Refinitiv and disseminates for information; they are cached here unchanged so results reproduce offline.

**Exchange-rate convention.** MAS quotes S$ per unit of foreign currency. The model uses the inverse,
$e_{i,t}$ = units of currency $i$ per S$, so a rise is an SGD appreciation, like a rise in the S$NEER.

## Run

```bash
python3 -m pip install -r requirements.txt
make download   # raw files from MAS and SingStat
make all        # tests, then rebuild derived data
make track      # daily use: fetch the latest MAS data, rebuild everything, print the summary table
```
