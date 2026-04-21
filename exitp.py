import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from PIL import Image
import pytesseract

# Page Configuration
st.set_page_config(page_title="Exit Pro", layout="wide", page_icon="📈")

st.title("Exit Pro 📈")
st.markdown("### Volatility-Adjusted Exit Algorithm")
st.markdown("*Institutional-grade dynamic stop-loss and profit-taking engine.*")

def calc_atr(df, period=14):
    """Calculate the Average True Range (ATR) for volatility measurement."""
    high_low = df['High'] - df['Low']
    high_close = np.abs(df['High'] - df['Close'].shift())
    low_close = np.abs(df['Low'] - df['Close'].shift())
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = np.max(ranges, axis=1)
    return true_range.rolling(period).mean()

def exit_algo(ticker, entry_price, position_type):
    """Core Quant Algorithm: Chandelier Exit based on 14-period ATR."""
    stock = yf.Ticker(ticker)
    df = stock.history(period="6mo")
    
    if df.empty:
        return None, None
    
    df['ATR'] = calc_atr(df)
    current_price = df['Close'].iloc[-1]
    current_atr = df['ATR'].iloc[-1]
    
    # Calculate Chandelier Exits and Targets
    if position_type == "Long":
        rolling_high = df['High'].rolling(20).max().iloc[-1]
        # Trailing stop is 2.5x ATR below the highest high of the last 20 periods
        stop_loss = rolling_high - (2.5 * current_atr)
        target_1 = entry_price + (2 * current_atr) 
        target_2 = entry_price + (4 * current_atr) 
    else:
        rolling_low = df['Low'].rolling(20).min().iloc[-1]
        # Trailing stop is 2.5x ATR above the lowest low of the last 20 periods
        stop_loss = rolling_low + (2.5 * current_atr)
        target_1 = entry_price - (2 * current_atr)
        target_2 = entry_price - (4 * current_atr)
        
    return {
        "current_price": current_price,
        "atr": current_atr,
        "stop_loss": stop_loss,
        "target_1": target_1,
        "target_2": target_2
    }, df

# --- Sidebar Input & OCR Processing ---
st.sidebar.header("📥 Input Position Data")
input_method = st.sidebar.radio("Data Entry Method", ["Manual Entry", "Screenshot Upload"])

ticker = ""
entry_price = 0.0
position_type = "Long"

if input_method == "Screenshot Upload":
    st.sidebar.markdown("Upload a screenshot of your broker's position tab (e.g., Kite/Zerodha).")
    uploaded_file = st.sidebar.file_uploader("Upload Image", type=["png", "jpg", "jpeg"])
    
    if uploaded_file is not None:
        image = Image.open(uploaded_file)
        st.sidebar.image(image, caption="Uploaded Screenshot", use_column_width=True)
        try:
            # Perform OCR to extract text from the broker screenshot
            text = pytesseract.image_to_string(image)
            st.sidebar.text_area("Extracted Text (OCR)", value=text, height=150)
            st.sidebar.caption("Please verify the extracted details and input them below to run the algo.")
        except Exception as e:
            st.sidebar.error("Tesseract OCR is not installed or failed. Please enter details manually.")
    
    st.sidebar.markdown("---")
    ticker = st.sidebar.text_input("Ticker Symbol (e.g., RELIANCE.NS)", value="RELIANCE.NS").upper()
    entry_price = st.sidebar.number_input("Entry Price", value=2800.0)
    position_type = st.sidebar.selectbox("Position Type", ["Long", "Short"])

else:
    ticker = st.sidebar.text_input("Ticker Symbol (e.g., RELIANCE.NS, TSLA)", value="RELIANCE.NS").upper()
    entry_price = st.sidebar.number_input("Entry Price", value=2800.0, step=1.0)
    position_type = st.sidebar.selectbox("Position Type", ["Long", "Short"])

# --- Main Dashboard & Output ---
if st.sidebar.button("Run Exit Strategy Engine"):
    with st.spinner("Crunching volatility data..."):
        stats, df = exit_algo(ticker, entry_price, position_type)
        
        if stats is None:
            st.error("Failed to fetch market data. Please verify the ticker symbol (ensure you use '.NS' for Indian stocks).")
        else:
            # 1. Top Level Metrics
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Current Price", f"₹{stats['current_price']:.2f}")
            
            pnl = (stats['current_price'] - entry_price) if position_type == "Long" else (entry_price - stats['current_price'])
            pnl_pct = (pnl / entry_price) * 100
            col2.metric("Unrealized PnL", f"₹{pnl:.2f}", f"{pnl_pct:.2f}%")
            col3.metric("Dynamic Stop Loss", f"₹{stats['stop_loss']:.2f}")
            col4.metric("Market Volatility (14D ATR)", f"₹{stats['atr']:.2f}")

            # 2. Algorithmic Recommendation
            st.markdown("### 🤖 Algorithmic Recommendation")
            if position_type == "Long" and stats['current_price'] < stats['stop_loss']:
                st.error(f"🚨 **LIQUIDATE**: Price has breached the 2.5 ATR trailing stop at {stats['stop_loss']:.2f}. The structural trend is likely broken.")
            elif position_type == "Short" and stats['current_price'] > stats['stop_loss']:
                st.error(f"🚨 **LIQUIDATE**: Price has breached the 2.5 ATR trailing stop at {stats['stop_loss']:.2f}. The structural trend is likely broken.")
            elif pnl > 0 and stats['current_price'] >= stats['target_1']:
                st.success(f"🟢 **SCALE OUT**: Initial volatility target reached ({stats['target_1']:.2f}). Recommend locking in 30-50% of profits and trailing the rest.")
            else:
                st.info("⏸️ **HOLD**: Price action is within normal market noise parameters. Maintain position and respect the dynamic stop loss.")

            st.markdown("---")
            
            # 3. Visual Strategy Map
            st.markdown("### Strategy Visualization")
            fig = go.Figure(data=[go.Candlestick(x=df.index,
                            open=df['Open'], high=df['High'],
                            low=df['Low'], close=df['Close'],
                            name='Price Action')])
            
            # Overlay entry, stop loss, and targets
            fig.add_hline(y=stats['stop_loss'], line_dash="dash", line_color="red", annotation_text="Trailing Stop (2.5 ATR)")
            fig.add_hline(y=stats['target_1'], line_dash="dot", line_color="green", annotation_text="Target 1 (2 ATR)")
            fig.add_hline(y=stats['target_2'], line_dash="dot", line_color="darkgreen", annotation_text="Target 2 (4 ATR)")
            fig.add_hline(y=entry_price, line_dash="solid", line_color="blue", annotation_text="Entry Price")
            
            fig.update_layout(
                title=f"{ticker} - Volatility Bounds & Exit Zones", 
                xaxis_rangeslider_visible=False, 
                template="plotly_dark",
                height=600
            )
            st.plotly_chart(fig, use_container_width=True)
