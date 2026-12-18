"""
analysis.py — rule-based signal scoring (free tier).

Each indicator casts one vote; the votes add up to a score from -5 to +5:

    RSI   +2 if RSI < 30 (oversold)         -2 if RSI > 70 (overbought)    else 0
    MACD  +2 on a bullish crossover         -2 on a bearish crossover      else 0
    SMA   +1 if price > SMA(50)             -1 if price < SMA(50)          else 0

    score >=  3  -> BUY
    score <= -3  -> SELL
    otherwise    -> NEUTRAL

The numbers live in config.py. This module is UI-free and language-free: it
returns signal ids (config.SIGNAL_*) and translation KEYS for the reasons, and
the UI turns them into Bengali/English text with `t()`.

    result = analyze_frame(ohlcv_df)
    t(result.signal_key)                       # "কেনার সংকেত"
    [t(r.key) for r in result.reasons]         # one reason per indicator

NOT financial advice. These are textbook rules; nothing here has been
back-tested for profitability.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Dict, Mapping, Optional, Tuple

import pandas as pd

from config import (
    MACD_CROSS_LOOKBACK,
    MACD_SCORE,
    RSI_OVERBOUGHT,
    RSI_OVERSOLD,
    RSI_SCORE,
    SIGNAL_BUY,
    SIGNAL_BUY_THRESHOLD,
    SIGNAL_NEUTRAL,
    SIGNAL_SELL,
    SIGNAL_SELL_THRESHOLD,
    SMA_SCORE,
)
from indicators import InsufficientDataError, add_indicators, required_candles

logger = logging.getLogger(__name__)

MAX_SCORE = RSI_SCORE + MACD_SCORE + SMA_SCORE
MIN_SCORE = -MAX_SCORE

# Columns produced by indicators.add_indicators() that this module reads.
_REQUIRED_COLUMNS = ("close", "rsi", "macd_hist", "sma_slow")


# ----------------------------------------------------------------------------
# Result types
# ----------------------------------------------------------------------------
@dataclass(frozen=True)
class Reason:
    """One indicator's vote.

    indicator: "rsi" | "macd" | "sma"
    key:       translation key, e.g. "rsi_oversold"
    points:    score contributed (negative = bearish)
    """

    indicator: str
    key: str
    points: int


@dataclass(frozen=True)
class AnalysisResult:
    signal: str                         # config.SIGNAL_BUY / SELL / NEUTRAL
    score: int                          # MIN_SCORE .. MAX_SCORE
    reasons: Tuple[Reason, ...]         # always 3 entries: rsi, macd, sma
    price: float                        # latest close
    change_pct: Optional[float]         # latest close vs previous candle's close
    rsi: Optional[float]
    macd: Optional[float]
    macd_signal: Optional[float]
    macd_hist: Optional[float]
    sma_fast: Optional[float]
    sma_slow: Optional[float]
    candle_time: Optional[pd.Timestamp]  # open time of the candle analysed (UTC)
    symbol: str = ""

    @property
    def signal_key(self) -> str:
        """Translation key for the signal, e.g. "signal_buy"."""
        return f"signal_{self.signal}"

    @property
    def reason_keys(self) -> Tuple[str, ...]:
        return tuple(r.key for r in self.reasons)


# ----------------------------------------------------------------------------
# Individual indicator votes (pure functions)
# ----------------------------------------------------------------------------
def _is_missing(value) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value)) or bool(pd.isna(value))


def _clean(value) -> Optional[float]:
    """numpy/pandas number -> plain float, or None when missing or not finite (inf from bad data)."""
    if _is_missing(value):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def score_rsi(rsi_value: Optional[float]) -> Reason:
    """+RSI_SCORE below RSI_OVERSOLD, -RSI_SCORE above RSI_OVERBOUGHT, else 0.

    The limits are strict: RSI of exactly 30 or 70 counts as neutral.
    """
    if _is_missing(rsi_value):
        return Reason("rsi", "rsi_neutral", 0)
    if rsi_value < RSI_OVERSOLD:
        return Reason("rsi", "rsi_oversold", RSI_SCORE)
    if rsi_value > RSI_OVERBOUGHT:
        return Reason("rsi", "rsi_overbought", -RSI_SCORE)
    return Reason("rsi", "rsi_neutral", 0)


def score_macd(
    macd_hist: pd.Series, lookback: int = MACD_CROSS_LOOKBACK
) -> Reason:
    """+MACD_SCORE on a recent bullish crossover, -MACD_SCORE on a bearish one.

    `macd_hist` is MACD line minus signal line. A bullish crossover means the
    histogram is above zero now and was at or below zero at some point within
    the previous `lookback` candles (the MACD line crossed above the signal
    line and is still above it). Bearish is the mirror image.
    No recent crossover (even if MACD is above/below the signal) -> 0.
    """
    if not isinstance(lookback, int) or isinstance(lookback, bool) or lookback < 1:
        raise ValueError("`lookback` must be an integer >= 1.")

    values = pd.Series(macd_hist).dropna()
    if len(values) < 2:
        return Reason("macd", "macd_neutral", 0)

    now = values.iloc[-1]
    earlier = values.iloc[-(lookback + 1) : -1]

    if now > 0 and (earlier <= 0).any():
        return Reason("macd", "macd_bullish", MACD_SCORE)
    if now < 0 and (earlier >= 0).any():
        return Reason("macd", "macd_bearish", -MACD_SCORE)
    return Reason("macd", "macd_neutral", 0)


def score_sma(price: Optional[float], sma_value: Optional[float]) -> Reason:
    """+SMA_SCORE if price is above the slow SMA, -SMA_SCORE if below, else 0."""
    if _is_missing(price) or _is_missing(sma_value):
        return Reason("sma", "sma_neutral", 0)
    if price > sma_value:
        return Reason("sma", "sma_above", SMA_SCORE)
    if price < sma_value:
        return Reason("sma", "sma_below", -SMA_SCORE)
    return Reason("sma", "sma_neutral", 0)


def signal_from_score(score: int) -> str:
    """Map a total score to BUY / SELL / NEUTRAL using the config thresholds."""
    if score >= SIGNAL_BUY_THRESHOLD:
        return SIGNAL_BUY
    if score <= SIGNAL_SELL_THRESHOLD:
        return SIGNAL_SELL
    return SIGNAL_NEUTRAL


# ----------------------------------------------------------------------------
# Analysis of one symbol
# ----------------------------------------------------------------------------
def analyze_enriched(
    enriched: pd.DataFrame,
    symbol: str = "",
    macd_lookback: int = MACD_CROSS_LOOKBACK,
) -> AnalysisResult:
    """Score a DataFrame that ALREADY has the indicator columns.

    Use `analyze_frame()` for raw OHLCV data; this exists so the scoring can be
    tested (and reused) without recomputing indicators.
    """
    missing = [c for c in _REQUIRED_COLUMNS if c not in enriched.columns]
    if missing:
        raise KeyError(f"Missing columns: {', '.join(missing)}. Run add_indicators() first.")
    if enriched.empty:
        raise InsufficientDataError(available=0, required=required_candles())

    last = enriched.iloc[-1]
    price = _clean(last["close"])
    if price is None:
        raise InsufficientDataError(available=0, required=required_candles())

    reasons = (
        score_rsi(_clean(last["rsi"])),
        score_macd(enriched["macd_hist"], macd_lookback),
        score_sma(price, _clean(last["sma_slow"])),
    )
    score = sum(r.points for r in reasons)

    change_pct: Optional[float] = None
    if len(enriched) >= 2:
        previous = _clean(enriched["close"].iloc[-2])
        if previous:  # not None and not 0
            change_pct = (price / previous - 1.0) * 100.0

    def column(name: str) -> Optional[float]:
        return _clean(last[name]) if name in enriched.columns else None

    candle_time = enriched.index[-1] if isinstance(enriched.index, pd.DatetimeIndex) else None

    return AnalysisResult(
        signal=signal_from_score(score),
        score=score,
        reasons=reasons,
        price=price,
        change_pct=change_pct,
        rsi=column("rsi"),
        macd=column("macd"),
        macd_signal=column("macd_signal"),
        macd_hist=column("macd_hist"),
        sma_fast=column("sma_fast"),
        sma_slow=column("sma_slow"),
        candle_time=candle_time,
        symbol=symbol,
    )


def analyze_frame(
    df: pd.DataFrame,
    symbol: str = "",
    skip_last_candle: bool = False,
    macd_lookback: int = MACD_CROSS_LOOKBACK,
) -> AnalysisResult:
    """Compute indicators for raw OHLCV data and score the latest candle.

    skip_last_candle: ignore the newest candle. The newest candle is usually
        still forming, so its RSI/MACD can change before it closes. Skipping it
        gives stable ("closed candle") signals but one period of delay.

    Raises indicators.InsufficientDataError if there are too few candles.
    """
    data = df.iloc[:-1] if skip_last_candle else df
    return analyze_enriched(add_indicators(data), symbol=symbol, macd_lookback=macd_lookback)


# ----------------------------------------------------------------------------
# Analysis of many symbols
# ----------------------------------------------------------------------------
def analyze_all(
    frames: Mapping[str, pd.DataFrame],
    skip_last_candle: bool = False,
) -> Tuple[Dict[str, AnalysisResult], Dict[str, Exception]]:
    """Analyze every frame; one bad symbol never stops the others.

    Returns (results, errors). `errors` holds InsufficientDataError / KeyError
    etc. per symbol, so the UI can show a message for each. Unexpected errors are
    logged by type only and also end up in `errors` (shown as a generic message).
    """
    results: Dict[str, AnalysisResult] = {}
    errors: Dict[str, Exception] = {}
    for symbol, frame in frames.items():
        try:
            results[symbol] = analyze_frame(frame, symbol, skip_last_candle)
        except (InsufficientDataError, KeyError, TypeError) as exc:
            errors[symbol] = exc
        except Exception as exc:  # noqa: BLE001 — one broken frame must never stop the other symbols
            logger.warning("Analysis failed for %s: %s", symbol, type(exc).__name__)
            errors[symbol] = exc
    return results, errors


def sort_results(results: Mapping[str, AnalysisResult]) -> list:
    """Strongest buy first, strongest sell last; ties sorted by symbol."""
    return sorted(results.values(), key=lambda r: (-r.score, r.symbol))
