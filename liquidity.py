"""
liquidity.py
Stock-level liquidity analysis: how easily you could actually enter/exit a
position without moving the price. Thin PSX names can give great technical
signals that are unrealistic to trade in size.
"""

import pandas as pd


def liquidity_profile(df: pd.DataFrame, window: int = 20) -> dict:
    """
    df must have columns: date, close, volume (after add_all_indicators, even better).
    Returns average daily traded value, volume stability, and a liquidity tier.
    """
    recent = df.tail(window).copy()
    recent["traded_value"] = recent["close"] * recent["volume"]

    avg_value = recent["traded_value"].mean()
    avg_volume = recent["volume"].mean()
    volume_std = recent["volume"].std()
    volume_cv = (volume_std / avg_volume) if avg_volume else float("nan")  # coefficient of variation

    zero_volume_days = int((recent["volume"] == 0).sum())

    # Tiering thresholds (PKR average daily traded value) - adjust to taste
    if avg_value >= 100_000_000:
        tier = "HIGH liquidity"
    elif avg_value >= 20_000_000:
        tier = "MEDIUM liquidity"
    elif avg_value >= 2_000_000:
        tier = "LOW liquidity"
    else:
        tier = "VERY LOW liquidity - caution"

    return {
        "avg_daily_traded_value_pkr": round(avg_value, 0),
        "avg_daily_volume_shares": round(avg_volume, 0),
        "volume_consistency_cv": round(volume_cv, 2) if pd.notna(volume_cv) else None,
        "zero_volume_days_in_window": zero_volume_days,
        "liquidity_tier": tier,
    }


def liquidity_adjustment(score: float, liq: dict) -> tuple[float, str]:
    """
    Optionally dampen a signal's confidence for illiquid stocks - a STRONG BUY
    on a stock trading a few thousand PKR a day is riskier to act on.
    """
    note = ""
    if liq["liquidity_tier"] == "VERY LOW liquidity - caution":
        score *= 0.5
        note = "Score halved: very low liquidity makes this signal unreliable/hard to execute."
    elif liq["liquidity_tier"] == "LOW liquidity":
        score *= 0.75
        note = "Score reduced 25%: low liquidity, expect wider spreads/slippage."
    return round(score, 2), note
