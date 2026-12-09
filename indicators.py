"""
indicators.py — technical indicators in pure pandas/numpy (no `ta` library).

All functions are pure: they never modify their input and never touch
Streamlit, the network or the disk, so they are easy to unit-test.

Conventions
-----------
- Input is a pandas Series of closing prices, oldest first.
- Output Series share the input's index. Values are NaN until enough candles
  exist ("warm-up"), so you never get a misleading number from too little data.
- `add_indicators()` is the entry point for the rest of the app. It enforces the
  minimum candle count and raises `InsufficientDataError` when data is too short.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from config import (
    MACD_FAST,
    MACD_SIGNAL,
    MACD_SLOW,
    MIN_CANDLES,
    RSI_PERIOD,
    SMA_FAST,
    SMA_SLOW,
)


class InsufficientDataError(ValueError):
    """Raised when there are not enough candles to compute reliable indicators."""

    def __init__(self, available: int, required: int):
        self.available = available
        self.required = required
        super().__init__(
            f"Not enough candles: {available} available, {required} required."
        )


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def _as_series(close: pd.Series) -> pd.Series:
    """Validate the input and return a float Series."""
    if not isinstance(close, pd.Series):
        raise TypeError("`close` must be a pandas Series.")
    return pd.to_numeric(close, errors="coerce").astype("float64")


def _check_period(name: str, value: int) -> None:
    if not isinstance(value, (int, np.integer)) or isinstance(value, bool) or value < 1:
        raise ValueError(f"`{name}` must be a positive integer, got {value!r}.")


def required_candles(
    rsi_period: int = RSI_PERIOD,
    macd_slow: int = MACD_SLOW,
    macd_signal: int = MACD_SIGNAL,
    sma_slow: int = SMA_SLOW,
) -> int:
    """Smallest candle count for which every indicator has a valid last value.

    Never lower than config.MIN_CANDLES, even if the periods are small.
    """
    needed = max(rsi_period + 1, macd_slow + macd_signal - 1, sma_slow)
    return max(MIN_CANDLES, needed)


# ----------------------------------------------------------------------------
# Simple Moving Average
# ----------------------------------------------------------------------------
def sma(close: pd.Series, period: int) -> pd.Series:
    """Simple moving average. First `period - 1` values are NaN."""
    _check_period("period", period)
    series = _as_series(close)
    return series.rolling(window=period, min_periods=period).mean().rename(f"sma_{period}")


# ----------------------------------------------------------------------------
# RSI (Wilder's smoothing)
# ----------------------------------------------------------------------------
def _rsi_from_averages(avg_gain: float, avg_loss: float) -> float:
    if avg_loss == 0:
        # No losses: 100 if there were gains, 50 for a perfectly flat series.
        return 50.0 if avg_gain == 0 else 100.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def rsi(close: pd.Series, period: int = RSI_PERIOD) -> pd.Series:
    """Relative Strength Index using Wilder's smoothing.

    The first average gain/loss is the plain mean of the first `period` price
    changes; later values use Wilder's recursion:
        avg = (previous_avg * (period - 1) + current) / period
    The first valid RSI is at index `period`; earlier values are NaN.
    """
    _check_period("period", period)
    series = _as_series(close)
    n = len(series)
    out = np.full(n, np.nan, dtype="float64")

    if n > period:
        delta = series.diff().to_numpy()
        gains = np.where(delta > 0, delta, 0.0)
        losses = np.where(delta < 0, -delta, 0.0)

        avg_gain = gains[1 : period + 1].mean()
        avg_loss = losses[1 : period + 1].mean()
        out[period] = _rsi_from_averages(avg_gain, avg_loss)

        for i in range(period + 1, n):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
            out[i] = _rsi_from_averages(avg_gain, avg_loss)

    return pd.Series(out, index=series.index, name="rsi")


# ----------------------------------------------------------------------------
# MACD
# ----------------------------------------------------------------------------
def macd(
    close: pd.Series,
    fast: int = MACD_FAST,
    slow: int = MACD_SLOW,
    signal: int = MACD_SIGNAL,
) -> pd.DataFrame:
    """MACD line, signal line and histogram.

    macd_line   = EMA(fast) - EMA(slow)
    signal_line = EMA(signal) of macd_line
    histogram   = macd_line - signal_line

    EMAs use `adjust=False` (the standard recursive form) and are NaN until
    their window is filled: macd_line from index `slow - 1`, signal from
    index `slow + signal - 2`.
    """
    for name, value in (("fast", fast), ("slow", slow), ("signal", signal)):
        _check_period(name, value)
    if fast >= slow:
        raise ValueError("`fast` must be smaller than `slow`.")

    series = _as_series(close)
    ema_fast = series.ewm(span=fast, adjust=False, min_periods=fast).mean()
    ema_slow = series.ewm(span=slow, adjust=False, min_periods=slow).mean()

    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    histogram = macd_line - signal_line

    return pd.DataFrame(
        {
            "macd": macd_line,
            "macd_signal": signal_line,
            "macd_hist": histogram,
        },
        index=series.index,
    )


# ----------------------------------------------------------------------------
# Main entry point
# ----------------------------------------------------------------------------
def add_indicators(
    df: pd.DataFrame,
    rsi_period: int = RSI_PERIOD,
    macd_fast: int = MACD_FAST,
    macd_slow: int = MACD_SLOW,
    macd_signal: int = MACD_SIGNAL,
    sma_fast: int = SMA_FAST,
    sma_slow: int = SMA_SLOW,
    min_candles: Optional[int] = None,
) -> pd.DataFrame:
    """Return a COPY of `df` with indicator columns added.

    Added columns: rsi, macd, macd_signal, macd_hist, sma_fast, sma_slow.

    - Column names are matched case-insensitively ("Close" or "close").
    - Rows with a missing close price are dropped before computing.
    - Raises InsufficientDataError if fewer candles than required remain.
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError("`df` must be a pandas DataFrame.")

    data = df.copy()
    data.columns = [str(c).lower() for c in data.columns]
    if "close" not in data.columns:
        raise KeyError("DataFrame must contain a 'close' column.")

    data["close"] = pd.to_numeric(data["close"], errors="coerce")
    data = data.dropna(subset=["close"])

    required = required_candles(rsi_period, macd_slow, macd_signal, sma_slow)
    if min_candles is not None:
        required = max(required, min_candles)
    if len(data) < required:
        raise InsufficientDataError(available=len(data), required=required)

    close = data["close"]
    data["rsi"] = rsi(close, rsi_period)
    data = data.join(macd(close, macd_fast, macd_slow, macd_signal))
    data["sma_fast"] = sma(close, sma_fast)
    data["sma_slow"] = sma(close, sma_slow)
    return data
