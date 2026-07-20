"""
outlook.py
Combines technical, liquidity, valuation, and news signals into one composite
"outlook" - a synthesis of everything currently known about a stock, not a
prediction of the future. Every contributing factor is listed transparently
so you can see exactly what's driving the read and disagree with any part
of it.
"""

import pandas as pd
from indicators import add_all_indicators
from signals import generate_signals
from liquidity import liquidity_profile, liquidity_adjustment
from financial_analysis import score_valuation
from news import fetch_news, news_score


def generate_outlook(ticker: str, history_df: pd.DataFrame, screener_snapshot: pd.DataFrame,
                      company_name: str = None) -> dict:
    """
    Args:
        ticker: PSX symbol, e.g. 'ENGRO'
        history_df: raw OHLCV DataFrame from data_fetcher.get_history()
        screener_snapshot: DataFrame from data_fetcher.get_screener_snapshot()
        company_name: optional full company name, improves news matching

    Returns a dict with each component score/notes plus a combined outlook.
    """
    factors = []
    weighted_total = 0.0
    weight_sum = 0.0

    # --- Technical (weight 3) ---
    df = add_all_indicators(history_df)
    scored = generate_signals(df)
    latest = scored.iloc[-1]
    liq = liquidity_profile(df)
    tech_score, liq_note = liquidity_adjustment(latest["score"], liq)
    factors.append({
        "factor": "Technical + liquidity",
        "score": tech_score,
        "weight": 3,
        "detail": f"{latest['signal']} - " + "; ".join(latest["reasons"][:3]) + (f" | {liq_note}" if liq_note else ""),
    })
    weighted_total += tech_score * 3
    weight_sum += 3

    # --- Valuation (weight 2) ---
    val = score_valuation(screener_snapshot)
    if "error" not in val:
        factors.append({
            "factor": "Valuation",
            "score": val["valuation_score"],
            "weight": 2,
            "detail": "; ".join(val["notes"][:3]),
        })
        weighted_total += val["valuation_score"] * 2
        weight_sum += 2

    # --- News (weight 2) ---
    articles = fetch_news(ticker, company_name)
    news = news_score(articles)
    # normalize news raw score to roughly the same -3..+3 range as other factors
    news_norm = max(-3, min(3, news["score"]))
    factors.append({
        "factor": "Recent news sentiment",
        "score": news_norm,
        "weight": 2,
        "detail": news["note"],
    })
    weighted_total += news_norm * 2
    weight_sum += 2

    composite = round(weighted_total / weight_sum, 2) if weight_sum else 0

    if composite >= 2:
        label = "CONSTRUCTIVE"
    elif composite >= 0.5:
        label = "MILDLY POSITIVE"
    elif composite > -0.5:
        label = "NEUTRAL / MIXED"
    elif composite > -2:
        label = "MILDLY NEGATIVE"
    else:
        label = "CAUTIONARY"

    return {
        "ticker": ticker,
        "composite_score": composite,
        "outlook_label": label,
        "factors": factors,
        "news_articles": articles,
        "disclaimer": (
            "This is a synthesis of currently available public information "
            "(price action, valuation, recent news) - not a prediction. It "
            "cannot see legislation, agreements, or discoveries before they "
            "are publicly reported, and does not include debt/cash-flow "
            "statement analysis (not available via free PSX data feeds)."
        ),
    }
