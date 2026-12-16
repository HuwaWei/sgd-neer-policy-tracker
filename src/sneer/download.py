"""Download raw data from official sources into data/raw/ and log each file in MANIFEST.csv.

Every download records source, URL, request parameters, UTC timestamp, size and SHA-256.
If a source cannot be reached the download raises; nothing is substituted.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import re
import time
from pathlib import Path

import requests

from . import config as C

TIMEOUT = 120
_session: requests.Session | None = None


def _http() -> requests.Session:
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers["User-Agent"] = C.USER_AGENT
    return _session


def _request(method: str, url: str, retries: int = 3, **kw) -> requests.Response:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            r = _http().request(method, url, timeout=TIMEOUT, **kw)
            r.raise_for_status()
            if re.search(br"<title>\s*Maintenance\s*</title>", r.content[:10000], re.I):
                raise RuntimeError(f"{url} returned a maintenance page. Use make snapshot for the dated study.")
            return r
        except requests.RequestException as exc:  # network or HTTP error
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Could not reach {url}: {last}") from last


# --- manifest ------------------------------------------------------------------
FIELDS = ["file", "source", "url", "request", "downloaded_utc", "bytes", "sha256"]


def _record(path: Path, source: str, url: str, request: str) -> None:
    data = path.read_bytes()
    row = {
        "file": path.relative_to(C.RAW).as_posix(),
        "source": source,
        "url": url,
        "request": request,
        "downloaded_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    rows = []
    if C.MANIFEST.exists():
        with C.MANIFEST.open(newline="") as f:
            rows = [r for r in csv.DictReader(f) if r["file"] != row["file"]]
    rows.append(row)
    rows.sort(key=lambda r: r["file"])
    with C.MANIFEST.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def _save(name: str, content: bytes, source: str, url: str, request: str) -> Path:
    C.RAW.mkdir(parents=True, exist_ok=True)
    path = C.RAW / name
    path.write_bytes(content)
    _record(path, source, url, request)
    return path


# --- sources -------------------------------------------------------------------
def sneer_weekly() -> Path:
    """MAS S$NEER, weekly average (week ending Friday), Jan 1999 = 100."""
    r = _request("GET", C.MAS_SNEER_API)
    payload = r.json()
    n = len(payload.get("elements", []))
    expected = payload["elements"][0]["no_of_rec"] if n else 0
    if n == 0 or n != expected:
        raise RuntimeError(f"S$NEER feed returned {n} rows, expected {expected}")
    return _save("mas_sneer_weekly.json", r.content, "MAS S$NEER (weekly average)",
                 C.MAS_SNEER_API, f"GET; page {C.MAS_SNEER_PAGE}")


def policy_decisions_page() -> Path:
    r = _request("GET", C.MAS_DECISIONS_PAGE)
    if "Changes to Policy Settings" not in r.text:
        raise RuntimeError("MAS decisions page layout changed: table header not found")
    return _save("mas_past_policy_decisions.html", r.content, "MAS past monetary policy decisions",
                 C.MAS_DECISIONS_PAGE, "GET")


def _form_fields(html: str) -> dict[str, str]:
    fields = {}
    for m in re.finditer(r"<input([^>]*)>", html):
        attrs = m.group(1)
        if 'type="hidden"' not in attrs:
            continue
        name = re.search(r'name="([^"]+)"', attrs)
        value = re.search(r'value="([^"]*)"', attrs)
        if name:
            fields[name.group(1)] = value.group(1) if value else ""
    return fields


def fx_export(year: int) -> bytes:
    """One calendar year of daily SGD exchange rates from the MAS Financial Database form."""
    page = _request("GET", C.MAS_FX_FORM).text
    fields = _form_fields(page)
    p = "ctl00$ContentPlaceHolder1$"
    fields.update({
        p + "StartYearDropDownList": str(year), p + "EndYearDropDownList": str(year),
        p + "StartMonthDropDownList": "1", p + "EndMonthDropDownList": "12",
        p + "FrequencyDropDownList": "D", p + "DownloadButton": "Download",
    })
    for i in range(3):
        fields[f"{p}EndOfPeriodPerUnitCheckBoxList${i}"] = "on"
    for i in range(18):
        fields[f"{p}EndOfPeriodPer100UnitsCheckBoxList${i}"] = "on"
    r = _request("POST", C.MAS_FX_FORM, data=fields)
    if "text/csv" not in r.headers.get("content-type", ""):
        raise RuntimeError(f"MAS FX download for {year} did not return CSV")
    return r.content


def fx_daily_year(year: int) -> Path:
    return _save(f"mas_fx_daily_{year}.csv", fx_export(year), "MAS Financial Database: exchange rates (daily)",
                 C.MAS_FX_FORM, f"POST form; {year}-01..{year}-12; frequency=Daily; all 21 currencies")


def domestic_rates_year(year: int) -> Path:
    """One calendar year of daily SORA from the MAS domestic interest rates form."""
    page = _request("GET", C.MAS_RATES_FORM).text
    fields = _form_fields(page)
    p = "ctl00$ContentPlaceHolder1$"
    labels = dict((lab.strip(), idx) for idx, lab in re.findall(
        r'id="ContentPlaceHolder1_ColumnsCheckBoxList_(\d+)"[^>]*/?>\s*<label[^>]*>([^<]*)<', page))
    missing = [c for c in C.MAS_RATES_COLUMNS if c not in labels]
    if missing:
        raise RuntimeError(f"MAS domestic rates form: columns not found {missing}")
    fields.update({p + "StartYearDropDownList": str(year), p + "EndYearDropDownList": str(year),
                   p + "StartMonthDropDownList": "1", p + "EndMonthDropDownList": "12",
                   p + "Button2": "Download"})
    for c in C.MAS_RATES_COLUMNS:
        fields[f"{p}ColumnsCheckBoxList${labels[c]}"] = "on"
    r = _request("POST", C.MAS_RATES_FORM, data=fields)
    if "text/csv" not in r.headers.get("content-type", ""):
        raise RuntimeError(f"MAS domestic rates download for {year} did not return CSV")
    return _save(f"mas_rates_daily_{year}.csv", r.content, "MAS domestic interest rates (daily)",
                 C.MAS_RATES_FORM, f"POST form; {year}-01..{year}-12; columns: {'; '.join(C.MAS_RATES_COLUMNS)}")


def swap_points() -> Path:
    """Latest US$/S$ forward swap points (MAS API: ~10 most recent fixes), appended to an archive."""
    r = _request("GET", C.MAS_SWAP_API)
    rows = r.json().get("elements", [])
    if not rows or len(rows) != rows[0]["no_of_rec"]:
        raise RuntimeError("MAS swap-points feed returned an unexpected row count")
    _save("mas_swap_points_latest.json", r.content, "MAS US$/S$ forward swap points (latest fixes)",
          C.MAS_SWAP_API, f"GET; page {C.MAS_SWAP_PAGE}")
    path = C.RAW / "mas_swap_points_archive.csv"
    keep = {}
    if path.exists():
        with path.open(newline="") as f:
            keep = {row["date"]: row for row in csv.DictReader(f)}
    for e in rows:
        keep[e["dy"]] = {"date": e["dy"], "month1": e["month1"], "month3": e["month3"], "month6": e["month6"],
                         "mas_updated": e["updatedat"][:10]}
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "month1", "month3", "month6", "mas_updated"])
        w.writeheader()
        w.writerows(sorted(keep.values(), key=lambda x: x["date"]))
    _record(path, "MAS US$/S$ forward swap points, archive of every fix seen by `update`", C.MAS_SWAP_API,
            "rows of mas_swap_points_latest.json appended at each download")
    return path


def nyfed_rate(rate: str) -> Path:
    """Full daily history of a USD overnight reference rate from the New York Fed."""
    kind, start = C.NYFED_RATES[rate]
    url = C.NYFED_API.format(kind=kind, rate=rate)
    params = {"startDate": start, "endDate": dt.date.today().isoformat()}
    r = _request("GET", url, params=params)
    n = len(r.json().get("refRates", []))
    if n < 100:
        raise RuntimeError(f"NY Fed {rate}: only {n} rows returned")
    return _save(f"nyfed_{rate}.json", r.content, f"Federal Reserve Bank of New York: {rate.upper()}",
                 url, f"GET startDate={start} endDate=<download date>")


def rates_all(years: list[int] | None = None) -> None:
    """Phase 5 inputs: SORA and other MAS rates, swap points, SOFR and EFFR."""
    for y in years or range(C.MAS_RATES_FIRST_YEAR, dt.date.today().year + 1):
        print("MAS rates", y, "...", domestic_rates_year(y).name)
        time.sleep(1)
    print("Swap points ...", swap_points().name)
    for rate in C.NYFED_RATES:
        print("NY Fed", rate, "...", nyfed_rate(rate).name)


def trade_by_market(table: str) -> Path:
    """Monthly merchandise trade by market. The API is queried one market name at a time."""
    names = sorted({n for v in C.TRADE_MARKETS.values() for n in v} | {C.TRADE_TOTAL_ROW})
    url = C.SINGSTAT_API.format(table=table)
    out, meta = {}, None
    for name in names:
        data = _request("GET", url, params={"search": name}).json()["Data"]
        meta = {k: v for k, v in data.items() if k != "row"}
        hits = [row for row in data["row"] if row["rowText"] == name]
        if len(hits) != 1:
            raise RuntimeError(f"SingStat {table}: expected one row named {name!r}, got {len(hits)}")
        out[name] = hits[0]
    blob = json.dumps({"meta": meta, "rows": out}, indent=1, sort_keys=True).encode()
    return _save(f"singstat_{table}.json", blob, f"SingStat Table Builder {table}: {C.SINGSTAT_TABLES[table]}",
                 url, f"GET ?search=<market> for {len(names)} market names")


def policy_statements(decisions_csv: Path | None = None) -> list[Path]:
    """Every Monetary Policy Statement linked from the decisions table (for the band-position wording)."""
    decisions_csv = decisions_csv or C.DATA / "mas_policy_decisions.csv"
    with decisions_csv.open(newline="") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        name = f"mps/mas_mps_{r['date']}.html"
        if (C.RAW / name).exists():          # statements never change once published
            out.append(C.RAW / name); continue
        (C.RAW / "mps").mkdir(parents=True, exist_ok=True)
        resp = _request("GET", r["statement_url"])
        out.append(_save(name, resp.content, "MAS Monetary Policy Statement", r["statement_url"], "GET"))
        time.sleep(1)
    return out


def download_all(fx_years: list[int] | None = None) -> None:
    this_year = dt.date.today().year
    print("S$NEER ...", sneer_weekly().name)
    print("Policy decisions ...", policy_decisions_page().name)
    years = fx_years or list(range(C.MAS_FX_FIRST_YEAR, this_year + 1))
    for y in years:
        print("FX", y, "...", fx_daily_year(y).name)
        time.sleep(1)
    for t in C.SINGSTAT_TABLES:
        print("Trade", t, "...", trade_by_market(t).name)
    from .parse import load_decisions
    load_decisions().to_csv(C.DATA / "mas_policy_decisions.csv", index=False)
    print("Policy statements ...", len(policy_statements()))
    rates_all()


def update_recent() -> None:
    """Refresh only the fast-moving files: S$NEER, decisions and the current FX year."""
    y = dt.date.today().year
    sneer_weekly(); policy_decisions_page(); fx_daily_year(y)
    from .parse import load_decisions
    load_decisions().to_csv(C.DATA / "mas_policy_decisions.csv", index=False)
    policy_statements()
    domestic_rates_year(y); swap_points()
    for rate in C.NYFED_RATES:
        nyfed_rate(rate)
    if dt.date.today().month in (1, 2):
        for table in C.SINGSTAT_TABLES:
            trade_by_market(table)
    if dt.date.today().month == 1:
        fx_daily_year(y - 1); domestic_rates_year(y - 1)

def snapshot_fx() -> None:
    """Restore only the missing private FX inputs for the 8 December 2026 snapshot.

    Verify every byte against the published manifest before writing anything.
    Never replace an existing file from another vintage.
    """
    with C.MANIFEST.open(newline="") as f:
        expected = {r["file"]: r["sha256"] for r in csv.DictReader(f)}
    if expected.get("mas_sneer_weekly.json") != "c55f20d1d880244ade866e7f1e482a5dc3e51b028324fe06011235ac1d8d3099":
        raise ValueError("Snapshot requires the original 8 Dec manifest in a fresh checkout")
    pending = {}
    for name, digest in expected.items():
        path = C.RAW / name
        if name.startswith("mas_fx_daily_") and not path.exists():
            year = int(path.stem[-4:])
            data = fx_export(year)
            if year == 2026:
                # Keep header, rows through 8 Dec and the two original footnotes.
                lines = data.splitlines(keepends=True)
                december = next(i for i, line in enumerate(lines) if b",Dec," in line)
                end = next(i for i in range(december, len(lines)) if b",08," in lines[i])
                footer = next(i for i in range(end+1, len(lines)) if not lines[i].strip())
                data = b"".join(lines[:end+1] + lines[footer:])
            pending[path] = data
            time.sleep(1)
        elif name.startswith(("mas_fx_daily_", "mas_rates_daily_", "mas_sneer_", "nyfed_", "singstat_")):
            data = path.read_bytes()
        else:
            continue
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"{name} differs from the manifest. Use a fresh checkout of the study revision.")
    for path, data in pending.items():
        path.write_bytes(data)
