"""
Tidemill - Data Fetcher
Fetches historical OHLCV data from crypto exchanges via ccxt.
"""

import ccxt
import pandas as pd
from datetime import datetime, timedelta
from config import DEFAULT_SYMBOL, DEFAULT_EXCHANGE, DEFAULT_TIMEFRAME, DEFAULT_DAYS


def fetch_ohlcv(
    symbol: str = DEFAULT_SYMBOL,
    exchange_id: str = DEFAULT_EXCHANGE,
    timeframe: str = DEFAULT_TIMEFRAME,
    days: int = DEFAULT_DAYS,
) -> pd.DataFrame:
    """
    Fetch historical OHLCV data and return as a clean DataFrame.

    Returns:
        DataFrame with columns: timestamp, open, high, low, close, volume
        Index is DatetimeIndex.
    """
    exchange_class = getattr(ccxt, exchange_id)
    exchange = exchange_class({"enableRateLimit": True})

    since = int((datetime.utcnow() - timedelta(days=days)).timestamp() * 1000)

    all_ohlcv = []
    while True:
        ohlcv = exchange.fetch_ohlcv(symbol, timeframe, since=since, limit=1000)
        if not ohlcv:
            break
        all_ohlcv.extend(ohlcv)
        since = ohlcv[-1][0] + 1  # Move past the last candle
        if len(ohlcv) < 1000:
            break

    df = pd.DataFrame(all_ohlcv, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
    df.set_index("timestamp", inplace=True)
    df = df[~df.index.duplicated(keep="first")]
    df.sort_index(inplace=True)

    print(f"Fetched {len(df)} candles for {symbol} ({timeframe}) from {exchange_id}")
    print(f"  Date range: {df.index[0]} → {df.index[-1]}")

    return df


def save_data(df: pd.DataFrame, filepath: str = "data.csv"):
    """Save data to CSV for reuse."""
    df.to_csv(filepath)
    print(f"  Saved to {filepath}")


def load_data(filepath: str = "data.csv") -> pd.DataFrame:
    """Load data from CSV."""
    df = pd.read_csv(filepath, index_col="timestamp", parse_dates=True)
    print(f"Loaded {len(df)} candles from {filepath}")
    return df


if __name__ == "__main__":
    df = fetch_ohlcv()
    save_data(df)
    print(df.tail())
