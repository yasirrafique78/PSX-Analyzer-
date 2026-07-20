"""
signals.py
Rule-based multi-factor scoring engine that turns indicators into a
BUY / SELL / HOLD signal with a confidence score and the reasons behind it.

This is NOT predictive AI - it's a transparent, explainable rule engine,
which is what you want for trading decisions (you can see exactly why
a signal fired). You can tune the weights below to match your own style.
"""

import pandas as pd


def score_row(row: pd.Series) -> dict:
    score = 0
    reasons = []

    # --- Trend ---
    if pd.notna(row.get("sma_20")) and pd.notna(row.get("sma_50")):
        if row["close"] > row["sma_20"] > row["sma_50"]:
            score += 2
            reasons.append("Price above SMA20 & SMA50 (uptrend)")
        elif row["close"] < row["sma_20"] < row["sma_50"]:
            score -= 2
            reasons.append("Price below SMA20 & SMA50 (downtrend)")

    if pd.notna(row.get("adx")) and row["adx"] > 25:
        reasons.append(f"Strong trend (ADX={row['adx']:.1f})")

    # --- MACD ---
    if pd.notna(row.get("macd")) and pd.notna(row.get("macd_signal")):
        if row["macd"] > row["macd_signal"] and row["macd_hist"] > 0:
            score += 1.5
            reasons.append("MACD bullish crossover")
        elif row["macd"] < row["macd_signal"] and row["macd_hist"] < 0:
            score -= 1.5
            reasons.append("MACD bearish crossover")

    # --- RSI ---
    if pd.notna(row.get("rsi_14")):
        if row["rsi_14"] < 30:
            score += 1.5
            reasons.append(f"RSI oversold ({row['rsi_14']:.1f})")
        elif row["rsi_14"] > 70:
            score -= 1.5
            reasons.append(f"RSI overbought ({row['rsi_14']:.1f})")

    # --- Stochastic ---
    if pd.notna(row.get("stoch_k")):
        if row["stoch_k"] < 20:
            score += 1
            reasons.append("Stochastic oversold")
        elif row["stoch_k"] > 80:
            score -= 1
            reasons.append("Stochastic overbought")

    # --- Bollinger Bands ---
    if pd.notna(row.get("bb_lower")) and row["close"] <= row["bb_lower"]:
        score += 1
        reasons.append("Price at/below lower Bollinger Band")
    elif pd.notna(row.get("bb_upper")) and row["close"] >= row["bb_upper"]:
        score -= 1
        reasons.append("Price at/above upper Bollinger Band")

    # --- Volume / liquidity confirmation ---
    if pd.notna(row.get("vol_ratio")):
        if row["vol_ratio"] > 1.5 and score > 0:
            score += 1
            reasons.append(f"Above-average volume confirms move ({row['vol_ratio']:.1f}x avg)")
        elif row["vol_ratio"] < 0.5:
            reasons.append("Low liquidity - signal less reliable")

    # --- Classify ---
    if score >= 3:
        label = "STRONG BUY"
    elif score >= 1.5:
        label = "BUY"
    elif score <= -3:
        label = "STRONG SELL"
    elif score <= -1.5:
        label = "SELL"
    else:
        label = "HOLD"

    return {"score": round(score, 2), "signal": label, "reasons": reasons}


def generate_signals(df: pd.DataFrame) -> pd.DataFrame:
    """Apply scoring to every row; returns df with signal/score/reasons columns."""
    results = df.apply(score_row, axis=1, result_type="expand")
    return pd.concat([df, results], axis=1)


def latest_signal(df: pd.DataFrame) -> dict:
    """Convenience: get the signal for the most recent trading day."""
    scored = generate_signals(df.tail(250))  # only need recent window for indicator warmup
    last = scored.iloc[-1]
    return {
        "date": str(last["date"]),
        "close": last["close"],
        "signal": last["signal"],
        "score": last["score"],
        "reasons": last["reasons"],
    }
