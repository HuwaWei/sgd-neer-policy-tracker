"""Turn the cached raw files in data/raw/ into tidy pandas objects.

Exchange-rate convention used throughout the project
----------------------------------------------------
MAS quotes bilateral rates as S$ per unit of foreign currency. The model uses the
inverse, e_{i,t} = units of currency i per 1 S$, so that a rise in e_{i,t} is an
SGD appreciation, the same direction as a rise in the S$NEER.
"""
from __future__ import annotations

import csv
import html as htmlmod
import io
import json
import re
from pathlib import Path

import pandas as pd

from . import config as C

# --- MAS policy decisions ------------------------------------------------------
_TAG = re.compile(r"<[^>]+>")


def _cell_text(cell: str) -> str:
    cell = re.sub(r"<mas-footnote.*?</mas-footnote>", "", cell, flags=re.S)
    text = htmlmod.unescape(_TAG.sub(" ", cell))
    return re.sub(r"\s+", " ", text).strip()


def _slope(text: str) -> tuple[str, str]:
    t = text.lower()
    if t in ("", "-"):
        return "none", ""
    if t.startswith("set at 0"):
        return "set_zero", ""
    size = "very slightly" if "very slightly" in t else "slightly" if "slightly" in t else ""
    if t.startswith("increase"):
        return "increase", size
    if t.startswith("reduce") or t.startswith("decrease"):
        return "decrease", size
    raise ValueError(f"Unrecognised slope text: {text!r}")


def _width(text: str) -> str:
    t = text.lower()
    if t in ("", "-"):
        return "none"
    if "widen" in t:
        return "widen"
    if "narrow" in t:
        return "narrow"
    raise ValueError(f"Unrecognised width text: {text!r}")


def _centre(text: str) -> tuple[str, str]:
    t = text.lower()
    if t in ("", "-"):
        return "none", ""
    direction = "up" if "upward" in t else "down" if "downward" in t else None
    if direction is None:
        raise ValueError(f"Unrecognised centre text: {text!r}")
    at = "below_prevailing" if "below prevailing" in t else "prevailing" if "prevailing" in t else ""
    return direction, at


def _stance(slope: str, centre: str) -> str:
    """Direction of the policy change implied by slope and centre (width alone is not a stance change)."""
    tighten = slope == "increase" or centre == "up"
    ease = slope in ("decrease", "set_zero") or centre == "down"
    if tighten and ease:
        return "mixed"
    return "tighten" if tighten else "ease" if ease else "unchanged"


def parse_decisions(html: str) -> pd.DataFrame:
    table = html[html.index("Changes to Policy Settings"):]
    body = table[table.index("<tbody>"): table.index("</tbody>")]
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", body, flags=re.S):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, flags=re.S)
        if len(cells) != 4:
            raise ValueError(f"Expected 4 cells, got {len(cells)}")
        date_txt, slope_txt, width_txt, centre_txt = (_cell_text(c) for c in cells)
        href = re.search(r'href="([^"]+)"', cells[0])
        off_cycle = date_txt.endswith("*")
        date = pd.to_datetime(date_txt.rstrip("*").strip(), format="%d %b %Y")
        slope, size = _slope(slope_txt)
        centre, centre_at = _centre(centre_txt)
        width = _width(width_txt)
        rows.append({
            "date": date.date(),
            "off_cycle": off_cycle,
            "slope_change": slope,
            "slope_size": size,
            "width_change": width,
            "centre_change": centre,
            "centre_level": centre_at,
            "stance": _stance(slope, centre),
            "mas_slope_text": slope_txt if slope_txt != "-" else "",
            "mas_width_text": width_txt if width_txt != "-" else "",
            "mas_centre_text": centre_txt if centre_txt != "-" else "",
            "statement_url": "https://www.mas.gov.sg" + href.group(1) if href else "",
        })
    df = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    if df["date"].duplicated().any():
        raise ValueError("Duplicate decision dates")
    return df


def load_decisions(path: Path | None = None) -> pd.DataFrame:
    """Parse MAS's decisions page. The page itself is not committed: in a fresh clone that has not run
    `make download`, fall back to the committed table it was parsed into (data/mas_policy_decisions.csv)."""
    if path is None and not (C.RAW / "mas_past_policy_decisions.html").exists():
        return decisions_from_csv()
    path = path or C.RAW / "mas_past_policy_decisions.html"
    return parse_decisions(path.read_text(encoding="utf-8"))


def decisions_from_csv(path: Path | None = None) -> pd.DataFrame:
    """Read data/mas_policy_decisions.csv back into exactly the frame parse_decisions returns."""
    df = pd.read_csv(path or C.DATA / "mas_policy_decisions.csv", keep_default_na=False, dtype=str)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    if not df["off_cycle"].isin(["True", "False"]).all() or df["date"].duplicated().any():
        raise ValueError("Invalid policy table")
    df["off_cycle"] = df["off_cycle"].map({"True": True, "False": False}).astype(bool)
    return df


# --- S$NEER --------------------------------------------------------------------
def parse_sneer(payload: dict) -> pd.Series:
    """Weekly S$NEER; the index date is the Friday that ends the averaging week."""
    el = payload["elements"]
    s = pd.Series([float(e["value"]) for e in el],
                  index=pd.to_datetime([e["date"] for e in el]), name="sneer").sort_index()
    if s.empty or not (s.index.day_of_week == 4).all() or not s.between(0, float("inf"), inclusive="neither").all():
        raise ValueError("Expected positive Friday S$NEER observations")
    s.index.name = "week_ending"
    if s.index.duplicated().any():
        raise ValueError("Duplicate S$NEER dates")
    return s


def load_sneer(path: Path | None = None) -> pd.Series:
    path = path or C.RAW / "mas_sneer_weekly.json"
    return parse_sneer(json.loads(path.read_text()))


# --- MAS daily bilateral rates ------------------------------------------------
_MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], start=1)}


def parse_fx_csv(text: str) -> pd.DataFrame:
    """MAS 'Exchange Rates (Daily)' CSV -> S$ per ONE unit of each currency (ISO columns)."""
    reader = list(csv.reader(io.StringIO(text)))
    header_idx = next(i for i, r in enumerate(reader) if r and r[0].startswith("End of Period"))
    labels = reader[header_idx][3:]
    label_to_iso = {lab: (iso, per) for iso, (lab, per) in C.MAS_FX_COLUMNS.items()}
    missing = [lab for lab in labels if lab not in label_to_iso]
    if missing:
        raise ValueError(f"Unknown MAS FX columns: {missing}")
    year = month = None
    records = []
    for r in reader[header_idx + 1:]:
        if len(r) < 4 or not r[2].strip().isdigit():
            continue
        year = int(r[0]) if r[0].strip() else year
        month = _MONTHS[r[1].strip()] if r[1].strip() else month
        rec = {"date": pd.Timestamp(year, month, int(r[2]))}
        for lab, val in zip(labels, r[3:]):
            iso, per = label_to_iso[lab]
            rec[iso] = float(val) / per if val.strip() else float("nan")
        records.append(rec)
    return pd.DataFrame(records).set_index("date").sort_index()


def load_fx_daily(raw: Path | None = None) -> pd.DataFrame:
    """All cached years, S$ per one unit of foreign currency, business days only."""
    raw = raw or C.RAW
    files = sorted(raw.glob("mas_fx_daily_*.csv"))
    if not files:
        raise FileNotFoundError("No MAS FX files in data/raw; run `python -m sneer download`")
    df = pd.concat([parse_fx_csv(f.read_text(encoding="utf-8-sig")) for f in files]).sort_index()
    years = [int(f.stem[-4:]) for f in files]
    if years != list(range(C.MAS_FX_FIRST_YEAR, years[-1] + 1)) or set(df.index.year) != set(years):
        raise ValueError("Incomplete FX cache. Fetch all years with make download or make snapshot.")
    if (df <= 0).any().any() or (df == float("inf")).any().any():
        raise ValueError("Invalid FX rate")
    if df.index.duplicated().any():
        raise ValueError("Duplicate FX dates across files")
    return df


def foreign_per_sgd(sgd_per_unit: pd.DataFrame) -> pd.DataFrame:
    """Invert MAS quotes: e_{i,t} = units of currency i per 1 S$ (rise = SGD appreciation)."""
    return 1.0 / sgd_per_unit


# --- Trade by market -------------------------------------------------------------
def _trade_rows(payload: dict) -> pd.DataFrame:
    out = {}
    for name, row in payload["rows"].items():
        vals = {}
        for col in row["columns"]:
            v = str(col["value"]).replace(",", "").strip()
            vals[pd.Period(col["key"], freq="M")] = float(v) if re.fullmatch(r"-?\d+(\.\d+)?", v) else float("nan")
        out[name] = pd.Series(vals)
    return pd.DataFrame(out).sort_index()


def load_trade_by_currency(raw: Path | None = None) -> pd.DataFrame:
    """Monthly total merchandise trade (imports + exports, S$ million) mapped to currencies."""
    raw = raw or C.RAW
    total = None
    for table in C.SINGSTAT_TABLES:
        df = _trade_rows(json.loads((raw / f"singstat_{table}.json").read_text()))
        total = df if total is None else total + df
    by_ccy = pd.DataFrame({ccy: total[names].sum(axis=1, min_count=len(names)) for ccy, names in C.TRADE_MARKETS.items()})
    by_ccy["TOTAL"] = total[C.TRADE_TOTAL_ROW]
    return by_ccy


# --- band-position wording in each Monetary Policy Statement ----------------------------
_POSITION = re.compile(
    r"(?i)(upper|lower) (half|end|bound)|mid-?point|middle of the|centre of the policy band|top of the|"
    r"in line with the (appreciating )?policy band")


def position_sentences(html_text: str, max_chars: int = 400) -> str:
    """Sentences of an MPS that describe where the S$NEER sits in the policy band."""
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html_text, flags=re.S)
    t = re.sub(r"\s+", " ", htmlmod.unescape(_TAG.sub(" ", t)))
    sents = [s.strip() for s in re.split(r"(?<=[.;])\s", t)
             if _POSITION.search(s) and "NEER" in s and not s.strip().startswith("MAS will")]
    sents = [re.sub(r"^(Chart 1 [^2]*?2 )", "", s) for s in sents]
    return " | ".join(sents)[:max_chars]
