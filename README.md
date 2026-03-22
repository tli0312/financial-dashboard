# Financial Dashboard

A Bloomberg-style, high-density financial terminal built with Python, Streamlit, and Plotly.

## Features

- **Dark Terminal Aesthetic**: High-contrast black and neon green color palette
- **Candlestick Chart**: OHLC price action with integrated volume bars
- **Moving Averages**: 50-day and 200-day SMA overlays
- **Technical Indicators**: RSI (14) and MACD (12, 26, 9) subplots
- **Key Statistics**: 3x3 grid with Market Cap, P/E, Beta, 52W High/Low, Dividend Yield, EPS
- **Fundamental Data**: Income Statement and Balance Sheet highlights
- **News Feed**: Latest 10 headlines for the selected ticker
- **Responsive Caching**: Fast timeframe switching with data caching

## Installation

```bash
# Navigate to the project directory
cd financial_dashboard

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Usage

```bash
# Run the dashboard
streamlit run app.py
```

The dashboard will open in your default browser at `http://localhost:8501`.

## Sidebar Controls

- **Ticker Symbol**: Enter any valid stock ticker (default: CRCL)
- **Timeframe**: Select from 1D, 5D, 1M, 3M, 6M, 1Y, 2Y, 5Y, MAX
- **Refresh**: Clear cache and reload all data

## Data Sources

- **Price Data**: Yahoo Finance via yfinance
- **Fundamentals**: Yahoo Finance API
- **News**: Yahoo Finance news feed

## Technical Indicators

- **RSI**: Relative Strength Index (14-period)
  - Above 70: Overbought
  - Below 30: Oversold

- **MACD**: Moving Average Convergence Divergence
  - Fast EMA: 12 periods
  - Slow EMA: 26 periods
  - Signal line: 9-period EMA of MACD

## Project Structure

```
financial_dashboard/
├── app.py              # Main application
├── requirements.txt    # Python dependencies
└── README.md          # This file
```

## License

MIT
