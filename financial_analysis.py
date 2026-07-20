"""
financial_analysis.py
Valuation & fundamentals scoring using PSX's screener snapshot data
(market cap, P/E, dividend yield, free float, 1yr change) - the actual
ratio data PSX exposes publicly. Compares a stock against its own sector
average to judge if it's cheap/expensive/high-yield relative to peers.
"""

import time
import pandas as pd
import psxdata


def build_sector_peer_pool(tickers: list, pause: float = 0.3) -> pd.DataFrame:
    """
    Build a peer-comparison table by fetching quote() for a list of tickers
    (e.g. all KSE-100 names, or a specific sector's names). Only uses the
    documented public `psxdata.quote()` call - no private/internal APIs.
    Pass the result into score_valuation(..., full_screener=this) for
    sector-relative P/E and dividend-yield comparisons.
    """
    rows = []
    for t in tickers:
        try:
            q = psxdata.quote(t)
            if q is not None and not q.empty:
                rows.append(q.iloc[0])
        except Exception:
            pass
        time.sleep(pause)
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def score_valuation(snapshot: pd.DataFrame, full_screener: pd.DataFrame = None) -> dict:
    """
    Produce a simple valuation read: is this stock cheap/expensive/high-yield
    vs the rest of the market (or its sector, if full_screener is supplied).
    """
    if snapshot is None or snapshot.empty:
        return {"error": "No screener data available for this ticker."}

    row = snapshot.iloc[0]
    pe = row.get("pe_ratio")
    dy = row.get("dividend_yield")
    ff = row.get("free_float")
    chg_1y = row.get("change_1y_pct")
    mcap = row.get("market_cap")

    notes = []
    score = 0

    peer_pool = full_screener if full_screener is not None and not full_screener.empty else None
    if peer_pool is not None and "sector" in peer_pool.columns:
        peers = peer_pool[peer_pool["sector"] == row.get("sector")]
        peer_pe = peers["pe_ratio"].median() if "pe_ratio" in peers else None
        peer_dy = peers["dividend_yield"].median() if "dividend_yield" in peers else None
    else:
        peer_pe = peer_dy = None

    if pd.notna(pe):
        if peer_pe and pd.notna(peer_pe):
            if pe < peer_pe * 0.8:
                score += 1.5
                notes.append(f"P/E ({pe:.1f}) well below sector median ({peer_pe:.1f}) - potentially undervalued")
            elif pe > peer_pe * 1.2:
                score -= 1
                notes.append(f"P/E ({pe:.1f}) well above sector median ({peer_pe:.1f}) - potentially expensive")
        else:
            notes.append(f"P/E ratio: {pe:.1f}")

    if pd.notna(dy):
        if dy > 8:
            score += 1
            notes.append(f"High dividend yield ({dy:.1f}%)")
        notes.append(f"Dividend yield: {dy:.1f}%")

    if pd.notna(ff):
        if ff < 10:
            notes.append(f"Low free float ({ff:.1f}%) - can amplify price swings")

    if pd.notna(chg_1y):
        notes.append(f"1-year price change: {chg_1y:+.1f}%")

    return {
        "market_cap": mcap,
        "pe_ratio": pe,
        "sector_median_pe": peer_pe,
        "dividend_yield_pct": dy,
        "free_float_pct": ff,
        "change_1y_pct": chg_1y,
        "valuation_score": round(score, 2),
        "notes": notes,
    }
