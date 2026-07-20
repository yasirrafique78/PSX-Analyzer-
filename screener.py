"""
screener.py
Scans a list of tickers (default: KSE-100) and prints/saves current signals for all of them.
Useful for a daily "what should I look at today" scan.

Usage:
    python screener.py                     # scans KSE-100
    python screener.py ENGRO LUCK OGDC HBL  # scans specific tickers
"""

import sys
import time
from datetime import date, timedelta
import pandas as pd

from data_fetcher import get_history, get_kse100_constituents
from indicators import add_all_indicators
from signals import latest_signal, generate_signals
from liquidity import liquidity_profile, liquidity_adjustment


def scan(tickers, lookback_days=250):
    start = str(date.today() - timedelta(days=lookback_days))
    rows = []
    for t in tickers:
        try:
            df = get_history(t, start=start)
            if df is None or df.empty or len(df) < 30:
                continue
            df = add_all_indicators(df)
            sig = latest_signal(df)
            liq = liquidity_profile(df)
            adj_score, liq_note = liquidity_adjustment(sig["score"], liq)
            rows.append({
                "ticker": t, **sig,
                "liquidity_tier": liq["liquidity_tier"],
                "adj_score": adj_score,
                "liquidity_note": liq_note,
            })
        except Exception as e:
            rows.append({"ticker": t, "signal": "ERROR", "score": None, "reasons": [str(e)]})
        time.sleep(0.3)  # be polite to the source site
    return pd.DataFrame(rows)


if __name__ == "__main__":
    tickers = sys.argv[1:] if len(sys.argv) > 1 else get_kse100_constituents()
    print(f"Scanning {len(tickers)} tickers...")
    result = scan(tickers)
    result = result.sort_values("adj_score", ascending=False)
    pd.set_option("display.max_rows", None)
    pd.set_option("display.width", 150)
    print(result[["ticker", "close", "signal", "score", "adj_score", "liquidity_tier"]])
    result.to_csv("screener_results.csv", index=False)
    print("\nSaved full results (with reasons) to screener_results.csv")
