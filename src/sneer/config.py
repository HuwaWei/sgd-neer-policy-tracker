"""Paths, source URLs and currency metadata shared by every module."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
MANIFEST = RAW / "MANIFEST.csv"

# Generic client name: no personal details are sent to any source.
USER_AGENT = "Mozilla/5.0 (compatible; sgd-neer-policy-tracker/1.0)"
# MAS may return maintenance HTML even with HTTP 200. Validate the payload before use.
# This is the standard crawler convention (as in "Mozilla/5.0 (compatible; Googlebot/2.1)"): it names this
# client openly and does not pose as a browser, in line with MAS's API terms on not masking client identity.

# --- Sources -----------------------------------------------------------------
# S$NEER: the JSON feed behind the chart on MAS's S$NEER statistics page.
# Each value is the *average for the week ending* on the (Friday) date; Jan 1999 = 100.
MAS_SNEER_PAGE = "https://www.mas.gov.sg/statistics/exchange-rates/s$neer"
MAS_SNEER_API = "https://www.mas.gov.sg/api/v1/MAS/chart/rev/sneer"

# Bilateral SGD rates: MAS Financial Database (Monthly Statistical Bulletin), daily,
# S$ per unit (EUR, GBP, USD) or per 100 units (all others), interbank mid around noon SGT.
MAS_FX_FORM = "https://eservices.mas.gov.sg/Statistics/msb/ExchangeRates.aspx"
# Publication lag. MAS gives no release calendar for the weekly S$NEER, so the as-of (vintage) checks assume one.
# (a) Weekly: a print for week w counts from w + PUB_LAG_DAYS (week ending Fri 27 Nov 2026, appeared Mon 7 Dec).
# (b) Monthly: every print of a calendar month counts from that month's last Friday + MONTHLY_LAG_DAYS. The evidence
#     favours (b): on 30 Dec 2026 the feed still ended on 27 Nov with one update date (7 Dec) for all weeks, and UOB
#     (15 Apr 2021) says MAS publishes the weekly averages at the beginning of each month.
PUB_LAG_DAYS = 10
MONTHLY_LAG_DAYS = 10
# Oldest the last print can be under monthly releases: 35 days between last Fridays + 14 days to release, less one.
MAX_PRINT_AGE_DAYS = 48

MAS_FX_FIRST_YEAR = 2003  # first year requested; daily coverage per currency is checked on parse

# Phase 5 (rates link). SGD money-market rates: MAS domestic interest rates form (daily).
MAS_RATES_FORM = "https://eservices.mas.gov.sg/Statistics/dir/DomesticInterestRates.aspx"
MAS_RATES_COLUMNS = ["SORA"]   # overnight SORA by value date
MAS_RATES_FIRST_YEAR = 2005
# US$/S$ forward swap points (Bloomberg fixings, published by MAS). The API serves only the latest ~10
# fixes, so every update also appends them to an archive.
MAS_SWAP_PAGE = "https://www.mas.gov.sg/statistics/exchange-rates/swap-points"
MAS_SWAP_API = "https://www.mas.gov.sg/api/v1/MAS/chart/rev/swappoint"
# USD overnight rates from the New York Fed Markets API (the originator of FRED's SOFR/EFFR series;
# FRED itself was unreachable from this machine).
NYFED_API = "https://markets.newyorkfed.org/api/rates/{kind}/{rate}/search.json"
NYFED_RATES = {"sofr": ("secured", "2018-04-02"), "effr": ("unsecured", "2000-07-03")}

# Policy decisions since the first Monetary Policy Statement (Feb 2001).
MAS_DECISIONS_PAGE = "https://www.mas.gov.sg/monetary-policy/past-monetary-policy-decisions"

# Singapore merchandise trade by market (Enterprise Singapore via SingStat Table Builder), S$ million.
SINGSTAT_API = "https://tablebuilder.singstat.gov.sg/api/table/tabledata/{table}"
SINGSTAT_TABLES = {
    "M451491": "Merchandise Imports By Region And Market, Monthly",
    "M451521": "Merchandise Exports By Region And Market, Monthly",
}

# --- Currencies ----------------------------------------------------------------
# ISO code -> (MAS column label, units of foreign currency the S$ quote refers to)
MAS_FX_COLUMNS: dict[str, tuple[str, int]] = {
    "EUR": ("S$ Per Unit of Euro", 1),
    "GBP": ("S$ Per Unit of Pound Sterling", 1),
    "USD": ("S$ Per Unit of US Dollar", 1),
    "AUD": ("S$ Per 100 Units of Australian Dollar", 100),
    "CAD": ("S$ Per 100 Units of Canadian Dollar", 100),
    "CNY": ("S$ Per 100 Units of Chinese Renminbi", 100),
    "HKD": ("S$ Per 100 Units of Hong Kong Dollar", 100),
    "INR": ("S$ Per 100 Units of Indian Rupee", 100),
    "IDR": ("S$ Per 100 Units of Indonesian Rupiah", 100),
    "JPY": ("S$ Per 100 Units of Japanese Yen", 100),
    "KRW": ("S$ Per 100 Units of Korean Won", 100),
    "MYR": ("S$ Per 100 Units of Malaysian Ringgit", 100),
    "TWD": ("S$ Per 100 Units of New Taiwan Dollar", 100),
    "NZD": ("S$ Per 100 Units of New Zealand Dollar", 100),
    "PHP": ("S$ Per 100 Units of Philippine Peso", 100),
    "QAR": ("S$ Per 100 Units of Qatar Riyal", 100),
    "SAR": ("S$ Per 100 Units of Saudi Arabia Riyal", 100),
    "CHF": ("S$ Per 100 Units of Swiss Franc", 100),
    "THB": ("S$ Per 100 Units of Thai Baht", 100),
    "AED": ("S$ Per 100 Units of UAE Dirham", 100),
    "VND": ("S$ Per 100 Units of Vietnamese Dong", 100),
}

# Currency -> SingStat market names whose trade is attributed to it.
# EUR uses the euro area as constituted in 2026 for the whole sample (a simplification).
EURO_AREA = [
    "Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Estonia", "Finland", "France",
    "Germany", "Greece", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg", "Malta",
    "Netherlands", "Portugal", "Slovakia", "Slovenia", "Spain",
]
TRADE_MARKETS: dict[str, list[str]] = {
    "CNY": ["Mainland China"],
    "MYR": ["Malaysia"],
    "USD": ["United States Of America"],
    "EUR": EURO_AREA,
    "TWD": ["Taiwan"],
    "HKD": ["Hong Kong"],
    "IDR": ["Indonesia"],
    "JPY": ["Japan"],
    "KRW": ["Republic Of Korea"],
    "THB": ["Thailand"],
    "INR": ["India"],
    "AUD": ["Australia"],
    "VND": ["Viet Nam"],
    "PHP": ["Philippines"],
    "GBP": ["United Kingdom"],
    "CHF": ["Switzerland"],
    "AED": ["United Arab Emirates"],
    "SAR": ["Saudi Arabia"],
    "QAR": ["Qatar"],
    "CAD": ["Canada"],
    "NZD": ["New Zealand"],
}
TRADE_TOTAL_ROW = "Total All Markets"
