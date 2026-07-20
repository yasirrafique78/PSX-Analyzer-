"""
data_fetcher.py
Wraps the `psxdata` library (pip install psxdata) to pull PSX market data.
psxdata scrapes the public PSX website - it's free, no API key, no login.
"""

import time
import requests
import pandas as pd
import psxdata
from datetime import date as _date, datetime as _datetime
from dateutil.relativedelta import relativedelta
from psxdata.parsers.html import parse_html_table
from psxdata.parsers.normalizers import coerce_numeric, parse_date_safely

_HIST_URL = "https://dps.psx.com.pk/historical"
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Referer": "https://dps.psx.com.pk/",
    "X-Requested-With": "XMLHttpRequest",
}


def _to_date(d):
    if d is None:
        return None
    if isinstance(d, _date):
        return d
    return _datetime.strptime(str(d)[:10], "%Y-%m-%d").date()


def _month_list(start: _date, end: _date) -> list:
    months = []
    cur = _date(start.year, start.month, 1)
    last = _date(end.year, end.month, 1)
    while cur <= last:
        months.append(cur)
        cur = cur + relativedelta(months=1)
    return months


def get_history(ticker: str, start: str, end: str = None) -> pd.DataFrame:
    """
    Fetch daily OHLCV history for a single ticker (e.g. 'ENGRO').

    PSX's real /historical endpoint requires 'month' and 'year' POST params
    per request (it does NOT return "all history" from a single symbol-only
    POST, despite what some libraries assume). This fetches one request per
    calendar month in the range and reuses psxdata's proven HTML table
    parser to convert each response into rows, avoiding known bugs in both
    `psxdata`'s open-ended date handling and `psx-data-reader`'s outdated
    column-name assumptions.
    """
    start_d = _to_date(start)
    end_d = _to_date(end) if end else _date.today()

    session = requests.Session()
    session.headers.update(_HEADERS)

    all_rows = []
    for month_start in _month_list(start_d, end_d):
        try:
            resp = session.post(
                _HIST_URL,
                data={"symbol": ticker, "month": month_start.month, "year": month_start.year},
                timeout=15,
            )
            resp.raise_for_status()
            rows = parse_html_table(resp.text)
            all_rows.extend(rows)
        except Exception:
            continue  # skip months that fail; partial data is still useful
        time.sleep(0.2)  # be polite to PSX's server

    if not all_rows:
        return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])

    df = pd.DataFrame(all_rows)
    df["date"] = df["date"].apply(parse_date_safely)
    for col in ("open", "high", "low", "close"):
        if col in df.columns:
            df[col] = df[col].apply(coerce_numeric).astype(float)
    if "volume" in df.columns:
        df["volume"] = df["volume"].apply(coerce_numeric)
        df["volume"] = pd.to_numeric(df["volume"], errors="coerce")

    df = df.dropna(subset=["date"])
    df = df.drop_duplicates(subset=["date"])
    df = df[(df["date"] >= pd.Timestamp(start_d)) & (df["date"] <= pd.Timestamp(end_d))]
    df = df.sort_values("date").reset_index(drop=True)
    return df[["date", "open", "high", "low", "close", "volume"]]


def get_live_quote(ticker: str) -> dict:
    """Fetch the latest live/delayed quote for a ticker."""
    return psxdata.quote(ticker)


def get_kse100_constituents() -> list:
    """Return list of tickers in the KSE-100 index."""
    idx = psxdata.indices("KSE100")
    # returns a DataFrame or list depending on version; normalize to list of symbols
    if isinstance(idx, pd.DataFrame):
        col = "symbol" if "symbol" in idx.columns else idx.columns[0]
        return idx[col].tolist()
    return list(idx)


def get_all_tickers() -> list:
    return psxdata.tickers()


def get_sectors() -> pd.DataFrame:
    return psxdata.sectors()


def get_screener_snapshot(ticker: str) -> pd.DataFrame:
    """
    Fetch the PSX screener snapshot for a ticker: sector, market_cap, price,
    pe_ratio, dividend_yield, free_float, volume_avg_30d, change_1y_pct.
    This is the real source of valuation ratios (not `fundamentals()` below).
    """
    return psxdata.quote(ticker)


def get_filing_list(ticker: str) -> pd.DataFrame:
    """
    Fetch the list of financial report filings (annual/quarterly reports) PSX
    has on record for this ticker: year, type, period_ended, posting_date,
    and a `document` link. This does NOT return parsed ratios - it's a list
    of filed documents. Useful for deep-diving a company's actual reports.
    """
    try:
        return psxdata.fundamentals(ticker)
    except Exception as e:
        return pd.DataFrame({"error": [str(e)]})
