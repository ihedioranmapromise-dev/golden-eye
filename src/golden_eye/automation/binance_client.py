"""
Binance public market-data client.

Uses Binance's public REST API (no API key/account needed -- this
endpoint serves public market data only, never trades or touches an
account). Returns data in the same shape the rest of golden_eye expects
(date, open, high, low, close, volume).

Binance API docs: https://binance-docs.github.io/apidocs/spot/en/#kline-candlestick-data
"""

from __future__ import annotations

import pandas as pd
import requests

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"

# Binance interval strings -> readable aliases
INTERVAL_DAILY = "1d"
INTERVAL_HOURLY = "1h"

MAX_LIMIT = 1000  # Binance's max candles per request


def fetch_klines(symbol: str, interval: str = INTERVAL_DAILY, limit: int = 500) -> pd.DataFrame:
    """
    Fetch recent OHLCV candles for a Binance symbol (e.g. 'BTCUSDT').

    Args:
        symbol: Binance trading pair symbol, e.g. 'BTCUSDT', 'ETHUSDT'.
        interval: candle interval, e.g. '1d', '1h', '4h', '15m'.
        limit: number of most recent candles to fetch (max 1000 per call).

    Returns:
        DataFrame with columns: date, open, high, low, close, volume.

    Raises:
        requests.HTTPError if the symbol is invalid or the API errors.
    """
    limit = min(limit, MAX_LIMIT)
    params = {"symbol": symbol.upper(), "interval": interval, "limit": limit}

    response = requests.get(BINANCE_KLINES_URL, params=params, timeout=15)
    response.raise_for_status()
    raw = response.json()

    if not raw:
        return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])

    # Binance kline format: [open_time, open, high, low, close, volume, close_time, ...]
    df = pd.DataFrame(raw, columns=[
        "open_time", "open", "high", "low", "close", "volume",
        "close_time", "quote_asset_volume", "n_trades",
        "taker_buy_base", "taker_buy_quote", "ignore",
    ])

    df["date"] = pd.to_datetime(df["open_time"], unit="ms")
    for col in ("open", "high", "low", "close", "volume"):
        df[col] = df[col].astype(float)

    return df[["date", "open", "high", "low", "close", "volume"]].sort_values("date").reset_index(drop=True)


def fetch_klines_safe(symbol: str, interval: str = INTERVAL_DAILY, limit: int = 500) -> tuple[pd.DataFrame | None, str | None]:
    """
    Same as fetch_klines, but never raises -- returns (df, error_message).
    Useful in automation contexts where one bad symbol shouldn't crash
    the whole daily job.
    """
    try:
        return fetch_klines(symbol, interval, limit), None
    except requests.RequestException as e:
        return None, f"Network/API error fetching {symbol}: {e}"
    except (ValueError, KeyError) as e:
        return None, f"Unexpected response shape for {symbol}: {e}"
