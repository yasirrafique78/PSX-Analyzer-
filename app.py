"""
PSX Analyzer - Streamlit Dashboard
Run with: streamlit run app.py
"""
 
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import date, timedelta
 
from data_fetcher import get_history, get_screener_snapshot, get_filing_list
from indicators import add_all_indicators
from signals import generate_signals
from liquidity import liquidity_profile, liquidity_adjustment
from financial_analysis import score_valuation
from outlook import generate_outlook
from news import market_pulse
 
st.set_page_config(page_title="PSX Analyzer", layout="wide")
 
st.title("📈 PSX Analyzer")
st.caption("Technical analysis & rule-based buy/sell signals for the Pakistan Stock Exchange. "
           "Not financial advice — a decision-support tool. Always verify before trading.")
 
# --- Sidebar controls ---
with st.sidebar:
    st.header("Settings")
    ticker = st.text_input("Ticker symbol", value="ENGRO").upper().strip()
    company_name = st.text_input("Company name (optional, improves news matching)", value="")
    lookback_days = st.slider("History (days)", 90, 1000, 400)
    start_date = date.today() - timedelta(days=lookback_days)
    run_btn = st.button("Analyze", type="primary")
 
    st.divider()
    if st.checkbox("Show general market news pulse"):
        for item in market_pulse():
            st.write(f"**{item['title']}**")
            st.caption(f"{item['source']} · {item['published']}")
 
if run_btn and ticker:
    try:
        with st.spinner(f"Fetching {ticker} data from PSX..."):
            df = get_history(ticker, start=str(start_date))
 
        if df is None or df.empty:
            st.error(f"No data returned for '{ticker}'. Check the symbol is correct (e.g. ENGRO, LUCK, OGDC, HBL).")
        else:
            raw_df = df.copy()
            snapshot = get_screener_snapshot(ticker)
 
            # --- Compute technical signal once, up front ---
            df = add_all_indicators(df)
            scored = generate_signals(df)
            latest = scored.iloc[-1]
            liq = liquidity_profile(df)
            adj_score, liq_note = liquidity_adjustment(latest["score"], liq)
 
            # --- Big, immediate up/down call based on chart analysis ---
            if adj_score >= 1.5:
                direction, emoji, banner_fn = "LIKELY UP", "📈", st.success
                plain = f"Based on current chart patterns, **{ticker} is showing bullish signals** — price and momentum are trending upward."
            elif adj_score <= -1.5:
                direction, emoji, banner_fn = "LIKELY DOWN", "📉", st.error
                plain = f"Based on current chart patterns, **{ticker} is showing bearish signals** — price and momentum are trending downward."
            else:
                direction, emoji, banner_fn = "SIDEWAYS / UNCLEAR", "↔️", st.warning
                plain = f"Based on current chart patterns, **{ticker} isn't showing a strong directional signal** right now — indicators are mixed."
            banner_fn(f"## {emoji} {direction}")
            st.write(plain)
            st.caption("This is a read of current technical indicators (trend, momentum, volume) — not a guarantee of what happens next. "
                       "See 'Overall Outlook' below for the fuller picture including valuation and news.")
 
            st.divider()
 
            # --- Overall Outlook (technical + valuation + news synthesis) ---
            st.subheader("🧭 Overall Outlook")
            with st.spinner("Synthesizing technical, valuation, and news signals..."):
                try:
                    outlook = generate_outlook(ticker, raw_df, snapshot, company_name or None)
                    oc1, oc2 = st.columns([1, 3])
                    oc1.metric("Composite Score", outlook["composite_score"])
                    oc2.subheader(outlook["outlook_label"])
                    for f in outlook["factors"]:
                        st.write(f"**{f['factor']}** (weight {f['weight']}, score {f['score']}): {f['detail']}")
                    st.caption(outlook["disclaimer"])
                    if outlook["news_articles"]:
                        with st.expander(f"Recent news mentions ({len(outlook['news_articles'])})"):
                            for a in outlook["news_articles"]:
                                st.write(f"[{a['sentiment']}] **{a['title']}** — {a['source']}, {a['published']}")
                                if a["themes"]:
                                    st.caption("Themes: " + ", ".join(a["themes"]))
                                st.write(a["link"])
                except Exception as e:
                    st.info(f"Outlook synthesis partially unavailable: {e}")
 
            st.divider()
 
            # --- Signal summary ---
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Last Close", f"{latest['close']:.2f}")
            c2.metric("Signal", latest["signal"])
            c3.metric("Score (liquidity-adj.)", f"{adj_score:.1f}", delta=f"raw {latest['score']:.1f}")
            c4.metric("RSI (14)", f"{latest['rsi_14']:.1f}" if pd.notna(latest['rsi_14']) else "n/a")
            if liq_note:
                st.warning(liq_note)
 
            signal_color = {
                "STRONG BUY": "🟢🟢", "BUY": "🟢", "HOLD": "🟡",
                "SELL": "🔴", "STRONG SELL": "🔴🔴"
            }
            st.subheader(f"{signal_color.get(latest['signal'],'')} {latest['signal']}")
            st.write("**Reasons:**")
            for r in latest["reasons"]:
                st.write(f"- {r}")
 
            # --- Price chart with indicators ---
            fig = go.Figure()
            fig.add_trace(go.Candlestick(
                x=scored["date"], open=scored["open"], high=scored["high"],
                low=scored["low"], close=scored["close"], name="Price"))
            fig.add_trace(go.Scatter(x=scored["date"], y=scored["sma_20"], name="SMA 20", line=dict(width=1)))
            fig.add_trace(go.Scatter(x=scored["date"], y=scored["sma_50"], name="SMA 50", line=dict(width=1)))
            fig.add_trace(go.Scatter(x=scored["date"], y=scored["bb_upper"], name="BB Upper",
                                      line=dict(width=1, dash="dot"), opacity=0.5))
            fig.add_trace(go.Scatter(x=scored["date"], y=scored["bb_lower"], name="BB Lower",
                                      line=dict(width=1, dash="dot"), opacity=0.5))
            fig.update_layout(height=500, xaxis_rangeslider_visible=False,
                               title=f"{ticker} Price & Indicators")
            st.plotly_chart(fig, use_container_width=True)
 
            # --- RSI / MACD panels ---
            c5, c6 = st.columns(2)
            with c5:
                fig_rsi = go.Figure()
                fig_rsi.add_trace(go.Scatter(x=scored["date"], y=scored["rsi_14"], name="RSI 14"))
                fig_rsi.add_hline(y=70, line_dash="dash", line_color="red")
                fig_rsi.add_hline(y=30, line_dash="dash", line_color="green")
                fig_rsi.update_layout(height=300, title="RSI (14)")
                st.plotly_chart(fig_rsi, use_container_width=True)
            with c6:
                fig_macd = go.Figure()
                fig_macd.add_trace(go.Scatter(x=scored["date"], y=scored["macd"], name="MACD"))
                fig_macd.add_trace(go.Scatter(x=scored["date"], y=scored["macd_signal"], name="Signal"))
                fig_macd.add_trace(go.Bar(x=scored["date"], y=scored["macd_hist"], name="Histogram"))
                fig_macd.update_layout(height=300, title="MACD")
                st.plotly_chart(fig_macd, use_container_width=True)
 
            # --- Volume ---
            fig_vol = go.Figure()
            fig_vol.add_trace(go.Bar(x=scored["date"], y=scored["volume"], name="Volume"))
            fig_vol.add_trace(go.Scatter(x=scored["date"], y=scored["vol_sma_20"], name="Vol SMA 20"))
            fig_vol.update_layout(height=250, title="Volume / Liquidity")
            st.plotly_chart(fig_vol, use_container_width=True)
 
            # --- Signal history table ---
            st.subheader("Recent Signal History")
            hist = scored[["date", "close", "rsi_14", "macd_hist", "signal", "score"]].tail(20).iloc[::-1]
            st.dataframe(hist, use_container_width=True)
 
            # --- Liquidity profile ---
            st.subheader("Liquidity Profile")
            lc1, lc2, lc3 = st.columns(3)
            lc1.metric("Avg Daily Traded Value", f"PKR {liq['avg_daily_traded_value_pkr']:,.0f}")
            lc2.metric("Avg Daily Volume", f"{liq['avg_daily_volume_shares']:,.0f} shares")
            lc3.metric("Liquidity Tier", liq["liquidity_tier"])
 
            # --- Financial / valuation analysis ---
            st.subheader("Valuation & Fundamentals")
            try:
                val = score_valuation(snapshot)
                if "error" in val:
                    st.info(val["error"])
                else:
                    vc1, vc2, vc3, vc4 = st.columns(4)
                    vc1.metric("P/E Ratio", f"{val['pe_ratio']:.1f}" if pd.notna(val['pe_ratio']) else "n/a")
                    vc2.metric("Dividend Yield", f"{val['dividend_yield_pct']:.1f}%" if pd.notna(val['dividend_yield_pct']) else "n/a")
                    vc3.metric("Free Float", f"{val['free_float_pct']:.1f}%" if pd.notna(val['free_float_pct']) else "n/a")
                    vc4.metric("1Y Change", f"{val['change_1y_pct']:+.1f}%" if pd.notna(val['change_1y_pct']) else "n/a")
                    for n in val["notes"]:
                        st.write(f"- {n}")
            except Exception as e:
                st.info(f"Valuation data unavailable: {e}")
 
            with st.expander("Recent financial report filings (raw list)"):
                filings = get_filing_list(ticker)
                st.dataframe(filings, use_container_width=True)
 
    except Exception as e:
        st.error(f"Error fetching/analyzing '{ticker}': {e}")
        st.info("If this is a network/scraping error, PSX's site structure may have changed, "
                "or the ticker symbol may be wrong. Try psxdata.tickers() to see valid symbols.")
else:
    st.info("Enter a PSX ticker symbol (e.g. ENGRO, LUCK, OGDC, HBL, PSO) in the sidebar and click Analyze.")
