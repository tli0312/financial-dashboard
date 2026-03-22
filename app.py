"""
Bloomberg-Style Financial Dashboard
A high-density, dark-mode financial dashboard for stock analysis.
"""

import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
import requests
from typing import Optional, Dict, Any, Tuple

# Page configuration
st.set_page_config(
    page_title="Financial Terminal",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Terminal-style dark theme CSS
TERMINAL_CSS = """
<style>
    /* Main background and text */
    .stApp {
        background-color: #0a0a0a;
        color: #00ff00;
    }

    /* Sidebar styling */
    [data-testid="stSidebar"] {
        background-color: #111111;
        border-right: 1px solid #333333;
    }

    [data-testid="stSidebar"] .stMarkdown {
        color: #00ff00;
    }

    /* Headers */
    h1, h2, h3, h4, h5, h6 {
        color: #00ff00 !important;
        font-family: 'Courier New', monospace !important;
    }

    /* Metric containers */
    [data-testid="stMetricValue"] {
        color: #00ff00 !important;
        font-family: 'Courier New', monospace !important;
    }

    [data-testid="stMetricLabel"] {
        color: #888888 !important;
        font-family: 'Courier New', monospace !important;
    }

    [data-testid="stMetricDelta"] {
        font-family: 'Courier New', monospace !important;
    }

    /* Text elements */
    .stMarkdown, p, span, label {
        color: #cccccc;
        font-family: 'Courier New', monospace;
    }

    /* Selectbox and input styling */
    .stSelectbox, .stTextInput {
        font-family: 'Courier New', monospace;
    }

    /* Radio buttons */
    .stRadio > label {
        color: #00ff00 !important;
    }

    /* Tables */
    .stDataFrame {
        font-family: 'Courier New', monospace;
    }

    table {
        background-color: #111111 !important;
        color: #00ff00 !important;
    }

    th {
        background-color: #1a1a1a !important;
        color: #00ff00 !important;
        border: 1px solid #333333 !important;
    }

    td {
        background-color: #0a0a0a !important;
        color: #cccccc !important;
        border: 1px solid #222222 !important;
    }

    /* Expander */
    .streamlit-expanderHeader {
        background-color: #1a1a1a !important;
        color: #00ff00 !important;
    }

    /* Divider */
    hr {
        border-color: #333333 !important;
    }

    /* Custom stat box */
    .stat-box {
        background-color: #111111;
        border: 1px solid #333333;
        border-radius: 4px;
        padding: 15px;
        text-align: center;
    }

    .stat-label {
        color: #888888;
        font-size: 12px;
        margin-bottom: 5px;
    }

    .stat-value {
        color: #00ff00;
        font-size: 18px;
        font-weight: bold;
    }

    /* News item styling */
    .news-item {
        background-color: #111111;
        border-left: 3px solid #00ff00;
        padding: 10px 15px;
        margin: 10px 0;
    }

    .news-title {
        color: #00ff00;
        font-weight: bold;
    }

    .news-source {
        color: #666666;
        font-size: 12px;
    }

    /* Gain/Loss colors */
    .gain { color: #00ff00 !important; }
    .loss { color: #ff3333 !important; }

    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
</style>
"""

st.markdown(TERMINAL_CSS, unsafe_allow_html=True)


# Data fetching functions with caching
@st.cache_data(ttl=300)  # Cache for 5 minutes
def fetch_stock_data(ticker: str, period: str = "1y") -> Optional[pd.DataFrame]:
    """Fetch historical stock data from yfinance."""
    try:
        stock = yf.Ticker(ticker)
        df = stock.history(period=period)
        if df.empty:
            return None
        return df
    except Exception as e:
        st.error(f"Error fetching price data: {str(e)}")
        return None


@st.cache_data(ttl=600)  # Cache for 10 minutes
def fetch_stock_info(ticker: str) -> Optional[Dict[str, Any]]:
    """Fetch stock fundamental information."""
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        return info if info else None
    except Exception as e:
        st.error(f"Error fetching stock info: {str(e)}")
        return None


@st.cache_data(ttl=600)
def fetch_financials(ticker: str) -> Tuple[Optional[pd.DataFrame], Optional[pd.DataFrame]]:
    """Fetch income statement and balance sheet data."""
    try:
        stock = yf.Ticker(ticker)
        income_stmt = stock.income_stmt
        balance_sheet = stock.balance_sheet
        return income_stmt, balance_sheet
    except Exception as e:
        st.error(f"Error fetching financials: {str(e)}")
        return None, None


@st.cache_data(ttl=900)  # Cache for 15 minutes
def fetch_news(ticker: str) -> list:
    """Fetch news for the given ticker.

    Normalizes both the old flat format and the new nested-under-'content'
    format introduced by Yahoo Finance in late 2024.
    """
    try:
        stock = yf.Ticker(ticker)
        raw = stock.news
        if not raw:
            return []

        normalized = []
        for item in raw[:10]:
            # New format: fields nested under 'content'
            if 'content' in item and isinstance(item['content'], dict):
                content = item['content']
                url = ''
                canonical = content.get('canonicalUrl')
                if isinstance(canonical, dict):
                    url = canonical.get('url', '')
                elif isinstance(canonical, str):
                    url = canonical

                pub_time = None
                pub_date_str = content.get('pubDate') or content.get('displayDate')
                if pub_date_str:
                    try:
                        from datetime import timezone
                        dt = datetime.fromisoformat(pub_date_str.replace('Z', '+00:00'))
                        pub_time = int(dt.timestamp())
                    except Exception:
                        pass

                normalized.append({
                    'title': content.get('title', ''),
                    'publisher': (content.get('provider') or {}).get('displayName', '') if isinstance(content.get('provider'), dict) else content.get('provider', ''),
                    'link': url,
                    'providerPublishTime': pub_time,
                })
            else:
                # Old flat format
                normalized.append(item)

        return normalized
    except Exception as e:
        st.warning(f"Could not fetch news: {str(e)}")
        return []


# Technical indicator calculations
def calculate_sma(data: pd.Series, window: int) -> pd.Series:
    """Calculate Simple Moving Average."""
    return data.rolling(window=window, min_periods=1).mean()


def calculate_rsi(data: pd.Series, periods: int = 14) -> pd.Series:
    """Calculate Relative Strength Index."""
    delta = data.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=periods).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=periods).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi


def calculate_macd(data: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """Calculate MACD, Signal line, and Histogram."""
    ema_fast = data.ewm(span=fast, adjust=False).mean()
    ema_slow = data.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


# Chart creation functions
def create_main_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    """Create the main candlestick chart with volume and SMAs."""
    # Calculate SMAs
    df['SMA50'] = calculate_sma(df['Close'], 50)
    df['SMA200'] = calculate_sma(df['Close'], 200)

    # Create subplot with secondary y-axis for volume
    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.75, 0.25],
        subplot_titles=(f'{ticker} Price Action', 'Volume')
    )

    # Candlestick
    fig.add_trace(
        go.Candlestick(
            x=df.index,
            open=df['Open'],
            high=df['High'],
            low=df['Low'],
            close=df['Close'],
            name='OHLC',
            increasing_line_color='#00ff00',
            decreasing_line_color='#ff3333',
            increasing_fillcolor='#00ff00',
            decreasing_fillcolor='#ff3333'
        ),
        row=1, col=1
    )

    # 50-day SMA
    fig.add_trace(
        go.Scatter(
            x=df.index,
            y=df['SMA50'],
            name='SMA 50',
            line=dict(color='#ffff00', width=1)
        ),
        row=1, col=1
    )

    # 200-day SMA
    fig.add_trace(
        go.Scatter(
            x=df.index,
            y=df['SMA200'],
            name='SMA 200',
            line=dict(color='#ff9900', width=1)
        ),
        row=1, col=1
    )

    # Volume bars
    colors = ['#00ff00' if df['Close'].iloc[i] >= df['Open'].iloc[i] else '#ff3333'
              for i in range(len(df))]

    fig.add_trace(
        go.Bar(
            x=df.index,
            y=df['Volume'],
            name='Volume',
            marker_color=colors,
            opacity=0.7
        ),
        row=2, col=1
    )

    # Update layout with terminal theme
    fig.update_layout(
        template='plotly_dark',
        paper_bgcolor='#0a0a0a',
        plot_bgcolor='#0a0a0a',
        font=dict(family='Courier New', color='#00ff00'),
        xaxis_rangeslider_visible=False,
        showlegend=True,
        legend=dict(
            bgcolor='rgba(0,0,0,0)',
            font=dict(color='#00ff00')
        ),
        height=500,
        margin=dict(l=50, r=50, t=50, b=30)
    )

    fig.update_xaxes(gridcolor='#222222', showgrid=True)
    fig.update_yaxes(gridcolor='#222222', showgrid=True)

    return fig


def create_rsi_chart(df: pd.DataFrame) -> go.Figure:
    """Create RSI indicator chart."""
    rsi = calculate_rsi(df['Close'])

    fig = go.Figure()

    # RSI line
    fig.add_trace(
        go.Scatter(
            x=df.index,
            y=rsi,
            name='RSI',
            line=dict(color='#00ffff', width=2)
        )
    )

    # Overbought/Oversold lines
    fig.add_hline(y=70, line_dash="dash", line_color="#ff3333", annotation_text="Overbought (70)")
    fig.add_hline(y=30, line_dash="dash", line_color="#00ff00", annotation_text="Oversold (30)")
    fig.add_hline(y=50, line_dash="dot", line_color="#666666")

    fig.update_layout(
        template='plotly_dark',
        paper_bgcolor='#0a0a0a',
        plot_bgcolor='#0a0a0a',
        font=dict(family='Courier New', color='#00ff00'),
        title=dict(text='RSI (14)', font=dict(size=14)),
        height=200,
        margin=dict(l=50, r=50, t=40, b=30),
        yaxis=dict(range=[0, 100])
    )

    fig.update_xaxes(gridcolor='#222222', showgrid=True)
    fig.update_yaxes(gridcolor='#222222', showgrid=True)

    return fig


def create_macd_chart(df: pd.DataFrame) -> go.Figure:
    """Create MACD indicator chart."""
    macd_line, signal_line, histogram = calculate_macd(df['Close'])

    fig = go.Figure()

    # Histogram
    colors = ['#00ff00' if val >= 0 else '#ff3333' for val in histogram]
    fig.add_trace(
        go.Bar(
            x=df.index,
            y=histogram,
            name='Histogram',
            marker_color=colors,
            opacity=0.7
        )
    )

    # MACD line
    fig.add_trace(
        go.Scatter(
            x=df.index,
            y=macd_line,
            name='MACD',
            line=dict(color='#00ffff', width=1.5)
        )
    )

    # Signal line
    fig.add_trace(
        go.Scatter(
            x=df.index,
            y=signal_line,
            name='Signal',
            line=dict(color='#ff9900', width=1.5)
        )
    )

    fig.update_layout(
        template='plotly_dark',
        paper_bgcolor='#0a0a0a',
        plot_bgcolor='#0a0a0a',
        font=dict(family='Courier New', color='#00ff00'),
        title=dict(text='MACD (12, 26, 9)', font=dict(size=14)),
        height=200,
        margin=dict(l=50, r=50, t=40, b=30),
        showlegend=True,
        legend=dict(
            orientation='h',
            yanchor='top',
            y=1.1,
            xanchor='left',
            x=0,
            bgcolor='rgba(0,0,0,0)',
            font=dict(size=10)
        )
    )

    fig.update_xaxes(gridcolor='#222222', showgrid=True)
    fig.update_yaxes(gridcolor='#222222', showgrid=True)

    return fig


# Formatting helpers
def format_large_number(num: Optional[float]) -> str:
    """Format large numbers with K, M, B suffixes."""
    if num is None or pd.isna(num):
        return "N/A"

    if abs(num) >= 1e12:
        return f"${num/1e12:.2f}T"
    elif abs(num) >= 1e9:
        return f"${num/1e9:.2f}B"
    elif abs(num) >= 1e6:
        return f"${num/1e6:.2f}M"
    elif abs(num) >= 1e3:
        return f"${num/1e3:.2f}K"
    else:
        return f"${num:.2f}"


def format_percentage(num: Optional[float]) -> str:
    """Format number as percentage."""
    if num is None or pd.isna(num):
        return "N/A"
    return f"{num:.2f}%"


def format_number(num: Optional[float], decimals: int = 2) -> str:
    """Format number with specified decimal places."""
    if num is None or pd.isna(num):
        return "N/A"
    return f"{num:.{decimals}f}"


# Main application
def main():
    # Sidebar
    st.sidebar.markdown("## 📊 TERMINAL")
    st.sidebar.markdown("---")

    # Ticker input
    ticker = st.sidebar.text_input(
        "TICKER SYMBOL",
        value="CRCL",
        max_chars=10
    ).upper().strip()

    # Timeframe selection
    st.sidebar.markdown("### TIMEFRAME")
    timeframe_options = {
        "1D": "1d",
        "5D": "5d",
        "1M": "1mo",
        "3M": "3mo",
        "6M": "6mo",
        "1Y": "1y",
        "2Y": "2y",
        "5Y": "5y",
        "MAX": "max"
    }

    selected_timeframe = st.sidebar.radio(
        "Select Period",
        options=list(timeframe_options.keys()),
        index=5,  # Default to 1Y
        horizontal=True
    )

    period = timeframe_options[selected_timeframe]

    st.sidebar.markdown("---")
    st.sidebar.markdown(f"**Last Updated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # Refresh button
    if st.sidebar.button("🔄 REFRESH DATA"):
        st.cache_data.clear()
        st.rerun()

    # Main content
    st.markdown(f"# 📈 {ticker} FINANCIAL TERMINAL")

    # Fetch all data
    with st.spinner("Loading data..."):
        df = fetch_stock_data(ticker, period)
        info = fetch_stock_info(ticker)
        income_stmt, balance_sheet = fetch_financials(ticker)
        news = fetch_news(ticker)

    if df is None or df.empty:
        st.error(f"Unable to fetch data for ticker: {ticker}. Please verify the symbol.")
        return

    # Current price and change
    current_price = df['Close'].iloc[-1]
    prev_price = df['Close'].iloc[-2] if len(df) > 1 else current_price
    price_change = current_price - prev_price
    pct_change = (price_change / prev_price) * 100 if prev_price != 0 else 0

    # Header metrics
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "CURRENT PRICE",
            f"${current_price:.2f}",
            f"{price_change:+.2f} ({pct_change:+.2f}%)"
        )

    with col2:
        if info:
            st.metric("MARKET CAP", format_large_number(info.get('marketCap')))
        else:
            st.metric("MARKET CAP", "N/A")

    with col3:
        st.metric("DAY HIGH", f"${df['High'].iloc[-1]:.2f}")

    with col4:
        st.metric("DAY LOW", f"${df['Low'].iloc[-1]:.2f}")

    st.markdown("---")

    # Main chart section
    main_chart = create_main_chart(df, ticker)
    st.plotly_chart(main_chart, use_container_width=True)

    # Technical indicators row
    col1, col2 = st.columns(2)

    with col1:
        rsi_chart = create_rsi_chart(df)
        st.plotly_chart(rsi_chart, use_container_width=True)

    with col2:
        macd_chart = create_macd_chart(df)
        st.plotly_chart(macd_chart, use_container_width=True)

    st.markdown("---")

    # Key Stats Grid and Fundamentals
    col_left, col_right = st.columns([1, 1])

    with col_left:
        st.markdown("### 📊 KEY STATISTICS")

        if info:
            # Create 3x3 stats grid
            stats_data = [
                ("Market Cap", format_large_number(info.get('marketCap'))),
                ("P/E Ratio", format_number(info.get('trailingPE'))),
                ("Beta", format_number(info.get('beta'))),
                ("52W High", f"${info.get('fiftyTwoWeekHigh', 'N/A'):.2f}" if info.get('fiftyTwoWeekHigh') else "N/A"),
                ("52W Low", f"${info.get('fiftyTwoWeekLow', 'N/A'):.2f}" if info.get('fiftyTwoWeekLow') else "N/A"),
                ("Dividend Yield", format_percentage(info.get('dividendYield', 0) * 100) if info.get('dividendYield') else "N/A"),
                ("EPS", format_number(info.get('trailingEps'))),
                ("Forward P/E", format_number(info.get('forwardPE'))),
                ("PEG Ratio", format_number(info.get('pegRatio')))
            ]

            # Display in 3x3 grid
            for i in range(0, 9, 3):
                c1, c2, c3 = st.columns(3)
                with c1:
                    st.markdown(f"""
                    <div class="stat-box">
                        <div class="stat-label">{stats_data[i][0]}</div>
                        <div class="stat-value">{stats_data[i][1]}</div>
                    </div>
                    """, unsafe_allow_html=True)
                with c2:
                    st.markdown(f"""
                    <div class="stat-box">
                        <div class="stat-label">{stats_data[i+1][0]}</div>
                        <div class="stat-value">{stats_data[i+1][1]}</div>
                    </div>
                    """, unsafe_allow_html=True)
                with c3:
                    st.markdown(f"""
                    <div class="stat-box">
                        <div class="stat-label">{stats_data[i+2][0]}</div>
                        <div class="stat-value">{stats_data[i+2][1]}</div>
                    </div>
                    """, unsafe_allow_html=True)
        else:
            st.warning("Unable to fetch key statistics")

    with col_right:
        st.markdown("### 📈 FUNDAMENTAL HEALTH")

        # Income Statement highlights
        if income_stmt is not None and not income_stmt.empty:
            st.markdown("**Income Statement (Latest)**")
            try:
                latest_income = income_stmt.iloc[:, 0]
                income_highlights = {
                    "Total Revenue": format_large_number(latest_income.get('Total Revenue')),
                    "Gross Profit": format_large_number(latest_income.get('Gross Profit')),
                    "Operating Income": format_large_number(latest_income.get('Operating Income')),
                    "Net Income": format_large_number(latest_income.get('Net Income'))
                }
                income_df = pd.DataFrame(list(income_highlights.items()), columns=['Metric', 'Value'])
                st.dataframe(income_df, use_container_width=True, hide_index=True)
            except Exception:
                st.warning("Income statement data unavailable")

        # Balance Sheet highlights
        if balance_sheet is not None and not balance_sheet.empty:
            st.markdown("**Balance Sheet (Latest)**")
            try:
                latest_balance = balance_sheet.iloc[:, 0]
                balance_highlights = {
                    "Total Assets": format_large_number(latest_balance.get('Total Assets')),
                    "Total Liabilities": format_large_number(latest_balance.get('Total Liabilities Net Minority Interest')),
                    "Total Equity": format_large_number(latest_balance.get('Stockholders Equity')),
                    "Cash & Equivalents": format_large_number(latest_balance.get('Cash And Cash Equivalents'))
                }
                balance_df = pd.DataFrame(list(balance_highlights.items()), columns=['Metric', 'Value'])
                st.dataframe(balance_df, use_container_width=True, hide_index=True)
            except Exception:
                st.warning("Balance sheet data unavailable")

    st.markdown("---")

    # News Feed
    st.markdown("### 📰 LATEST NEWS")

    if news:
        # Filter out items without valid titles
        valid_news = [item for item in news[:10] if item.get('title') and item.get('title').strip()]

        if valid_news:
            for item in valid_news:
                title = item.get('title', '').strip()
                publisher = item.get('publisher', '').strip() or 'Unknown'
                link = item.get('link', '#')
                published = item.get('providerPublishTime', None)

                pub_date = ""
                if published:
                    try:
                        pub_date = datetime.fromtimestamp(published).strftime('%Y-%m-%d %H:%M')
                    except Exception:
                        pub_date = ""

                st.markdown(f"""
                <div class="news-item">
                    <div class="news-title"><a href="{link}" target="_blank" style="color: #00ff00; text-decoration: none;">{title}</a></div>
                    <div class="news-source">{publisher} | {pub_date}</div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("No recent news available for this ticker.")
    else:
        st.info("No recent news available for this ticker.")

    # Footer
    st.markdown("---")
    st.markdown(
        "<div style='text-align: center; color: #666666; font-size: 12px;'>"
        "Data provided by Yahoo Finance | Dashboard built with Streamlit & Plotly"
        "</div>",
        unsafe_allow_html=True
    )


if __name__ == "__main__":
    main()
