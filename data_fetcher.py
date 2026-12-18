"""
data_fetcher.py — OHLCV market data for SC Scan (Binance + yfinance).

What the rest of the app uses
-----------------------------
    fetch_ohlcv(symbol, market, timeframe) -> DataFrame
    fetch_many(symbols, market, timeframe, progress_callback=None) -> ScanData
    describe_error(exc, symbol=None) -> (translation_key, params)

Guarantees
----------
- Returned DataFrame: UTC DatetimeIndex named "time" (oldest first), float
  columns open/high/low/close/volume, at least `required_candles()` rows.
  NOTE: the last row may be a candle that is still forming.
- Every failure is a catchable exception (see the hierarchy below) so the UI can
  show a friendly message via translations. Nothing here touches the UI except
  the @st.cache_data decorator.
- Only PUBLIC market data is requested. No API keys are used or needed.

Exceptions raised
-----------------
    DataFetchError                 (base class)
     ├─ InvalidSymbolError         bad / unknown symbol
     ├─ InvalidTimeframeError      timeframe not supported for that market
     ├─ NoDataError                provider answered, but with no usable candles
     ├─ NetworkError               timeouts, connection problems, 5xx
     ├─ RateLimitError             HTTP 429/418 or yfinance rate limit
     └─ BinanceBlockedError        HTTP 451/403 (region/IP blocked)
    indicators.InsufficientDataError   too few candles for reliable indicators
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Deque, Dict, List, Optional, Sequence, Tuple

import pandas as pd
import requests
import streamlit as st

from config import (
    APP_VERSION,
    BINANCE_BASE_URLS,
    BINANCE_KLINES_LIMIT,
    BINANCE_KLINES_PATH,
    CACHE_TTL_SECONDS,
    CRYPTO_TIMEFRAMES,
    DEFAULT_MARKET,
    DEFAULT_TIMEFRAME,
    MARKET_CRYPTO,
    MARKET_STOCKS,
    MARKETS,
    MAX_SYMBOLS_PER_SCAN,
    REQUEST_MAX_RETRIES,
    REQUEST_TIMEOUT_SECONDS,
    STOCK_TIMEFRAMES,
    YF_TIMEFRAME_MAP,
)
from indicators import InsufficientDataError, required_candles

logger = logging.getLogger(__name__)

OHLCV_COLUMNS = ["open", "high", "low", "close", "volume"]

_HEADERS = {"User-Agent": f"SC-Scan/{APP_VERSION}"}
_BACKOFF_BASE_SECONDS = 0.5

# Kept as a module variable so tests can replace it and run instantly.
_sleep = time.sleep

# Server-wide budget of UNCACHED provider requests per minute (all sessions together).
# Without it, many visitors scanning different symbols could exhaust the shared IP quota and get
# the whole server banned by Binance / Yahoo. Cached results do not count.
UPSTREAM_MAX_PER_MINUTE = 600
_upstream_lock = threading.Lock()
_upstream_hits: Deque[float] = deque()


def _reserve_upstream_slot(symbol: str = "") -> None:
    """Count one provider request; raise RateLimitError (stops the scan politely) when over budget."""
    now = time.monotonic()
    with _upstream_lock:
        while _upstream_hits and now - _upstream_hits[0] > 60:
            _upstream_hits.popleft()
        if len(_upstream_hits) >= UPSTREAM_MAX_PER_MINUTE:
            raise RateLimitError(symbol, "server request budget reached")
        _upstream_hits.append(now)


# ----------------------------------------------------------------------------
# Exceptions
# ----------------------------------------------------------------------------
class DataFetchError(Exception):
    """Base class for every data-fetching failure.

    `translation_key` is the key in translations.py the UI should show.
    """

    translation_key = "error_data_fetch"

    def __init__(self, symbol: str = "", detail: str = ""):
        self.symbol = symbol
        self.detail = detail
        message = f"{type(self).__name__}"
        if symbol:
            message += f" [{symbol}]"
        if detail:
            message += f": {detail}"
        super().__init__(message)


class InvalidSymbolError(DataFetchError):
    translation_key = "error_invalid_symbol"


class InvalidTimeframeError(DataFetchError):
    translation_key = "error_generic"


class NoDataError(DataFetchError):
    translation_key = "error_data_fetch"


class NetworkError(DataFetchError):
    translation_key = "error_network"


class RateLimitError(DataFetchError):
    translation_key = "error_rate_limited"


class BinanceBlockedError(DataFetchError):
    translation_key = "error_binance_blocked"


# Errors that will hit every remaining symbol too, so a scan should stop early.
SYSTEMIC_ERRORS = (BinanceBlockedError, RateLimitError)


def describe_error(
    exc: BaseException, symbol: Optional[str] = None
) -> Tuple[str, Dict[str, str]]:
    """Map any exception to (translation_key, params) for `t(key, **params)`."""
    sym = symbol or getattr(exc, "symbol", "") or ""
    if isinstance(exc, InsufficientDataError):
        return "error_not_enough_data", {"symbol": sym}
    if isinstance(exc, DataFetchError):
        return exc.translation_key, {"symbol": sym}
    return "error_generic", {}


# ----------------------------------------------------------------------------
# Input validation
# ----------------------------------------------------------------------------
# Strict allow-lists: user-typed symbols end up in URLs and provider calls.
_CRYPTO_SYMBOL_RE = re.compile(r"^[A-Z0-9]{5,20}$")  # BTCUSDT
_STOCK_SYMBOL_RE = re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,14}$")  # AAPL, BRK-B


def normalize_symbol(symbol: str, market: str) -> str:
    """Trim + upper-case a symbol and validate it for the given market."""
    if not isinstance(symbol, str):
        raise InvalidSymbolError(str(symbol), "symbol must be text")
    cleaned = symbol.strip().upper()
    pattern = _CRYPTO_SYMBOL_RE if market == MARKET_CRYPTO else _STOCK_SYMBOL_RE
    if not pattern.match(cleaned):
        raise InvalidSymbolError(symbol.strip()[:30], "unsupported symbol format")
    return cleaned


def _validate_market(market: str) -> str:
    if market not in MARKETS:
        raise DataFetchError("", f"unknown market {market!r}")
    return market


def validate_timeframe(market: str, timeframe: str) -> str:
    allowed = CRYPTO_TIMEFRAMES if market == MARKET_CRYPTO else STOCK_TIMEFRAMES
    if timeframe not in allowed:
        raise InvalidTimeframeError(
            "", f"timeframe {timeframe!r} not supported for {market}"
        )
    return timeframe


# ----------------------------------------------------------------------------
# Shared helpers
# ----------------------------------------------------------------------------
def _backoff(attempt: int) -> None:
    """Sleep before the next retry; no sleep after the final attempt."""
    if attempt < REQUEST_MAX_RETRIES:
        _sleep(_BACKOFF_BASE_SECONDS * (2**attempt))


def _normalize_frame(df: pd.DataFrame, symbol: str) -> pd.DataFrame:
    """Turn a provider DataFrame into the standard OHLCV format."""
    data = df.copy()
    data.columns = [str(c).lower() for c in data.columns]

    missing = [c for c in OHLCV_COLUMNS if c not in data.columns]
    if missing:
        raise DataFetchError(symbol, f"missing columns: {', '.join(missing)}")

    data = data[OHLCV_COLUMNS].apply(pd.to_numeric, errors="coerce")

    index = pd.DatetimeIndex(data.index)
    index = index.tz_localize("UTC") if index.tz is None else index.tz_convert("UTC")
    data.index = index.rename("time")

    data = data[~data.index.duplicated(keep="last")].sort_index()
    data = data.dropna(subset=["close"])
    if data.empty:
        raise NoDataError(symbol, "no usable candles")
    return data


# ----------------------------------------------------------------------------
# Binance
# ----------------------------------------------------------------------------
def _fetch_binance_raw(symbol: str, timeframe: str) -> list:
    """Download raw kline rows, trying each base URL with retries."""
    params = {"symbol": symbol, "interval": timeframe, "limit": BINANCE_KLINES_LIMIT}
    blocked_urls = 0
    last_error: Optional[DataFetchError] = None

    for base in BINANCE_BASE_URLS:
        url = base.rstrip("/") + BINANCE_KLINES_PATH

        for attempt in range(REQUEST_MAX_RETRIES + 1):
            try:
                resp = requests.get(
                    url, params=params, headers=_HEADERS, timeout=REQUEST_TIMEOUT_SECONDS
                )
            except (requests.Timeout, requests.ConnectionError) as exc:
                last_error = NetworkError(symbol, type(exc).__name__)
                _backoff(attempt)
                continue  # transient: retry
            except requests.RequestException as exc:
                last_error = NetworkError(symbol, type(exc).__name__)
                break  # not worth retrying; try next URL

            status = resp.status_code

            if status == 200:
                try:
                    rows = resp.json()
                except ValueError:
                    last_error = DataFetchError(symbol, "response was not valid JSON")
                    break
                if not isinstance(rows, list):
                    last_error = DataFetchError(symbol, "unexpected response shape")
                    break
                return rows

            if status in (451, 403):  # region / IP / WAF block
                blocked_urls += 1
                logger.warning("Binance blocked request (HTTP %s) at %s", status, base)
                break  # a retry will not help; try the next URL

            if status in (418, 429):  # rate limited; other hosts share the quota
                raise RateLimitError(symbol, f"HTTP {status}")

            if status == 400:
                try:
                    code = resp.json().get("code")
                except (ValueError, AttributeError):
                    code = None
                if code == -1121:
                    raise InvalidSymbolError(symbol, "unknown symbol on Binance")
                raise DataFetchError(symbol, f"bad request (HTTP 400, code {code})")

            if status >= 500:
                last_error = NetworkError(symbol, f"HTTP {status}")
                _backoff(attempt)
                continue  # transient: retry

            last_error = DataFetchError(symbol, f"HTTP {status}")
            break

    # Every URL failed.
    if blocked_urls and (last_error is None or blocked_urls == len(BINANCE_BASE_URLS)):
        raise BinanceBlockedError(symbol, "blocked from this server")
    raise last_error or DataFetchError(symbol, "no response from Binance")


def _binance_to_frame(rows: list, symbol: str) -> pd.DataFrame:
    if not rows:
        raise NoDataError(symbol, "empty response from Binance")
    try:
        raw = pd.DataFrame(rows).iloc[:, :6]
        raw.columns = ["open_time", *OHLCV_COLUMNS]
        raw.index = pd.to_datetime(
            pd.to_numeric(raw["open_time"]), unit="ms", utc=True
        )
    except (ValueError, TypeError, KeyError, IndexError) as exc:
        raise DataFetchError(symbol, f"malformed Binance data ({type(exc).__name__})") from exc
    return _normalize_frame(raw.drop(columns="open_time"), symbol)


# ----------------------------------------------------------------------------
# yfinance
# ----------------------------------------------------------------------------
def _is_rate_limit_error(exc: BaseException) -> bool:
    # yfinance's rate-limit exception class differs between versions, so match
    # on the class name / message instead of importing a specific class.
    text = f"{type(exc).__name__} {exc}".lower()
    return "ratelimit" in text or "too many requests" in text or "rate limit" in text


def _fetch_yfinance_raw(symbol: str, timeframe: str) -> pd.DataFrame:
    settings = YF_TIMEFRAME_MAP[timeframe]
    try:
        import yfinance as yf  # imported lazily: heavy, and optional for crypto-only use
    except ImportError as exc:
        raise DataFetchError(symbol, "yfinance is not installed") from exc

    last_error: Optional[DataFetchError] = None
    for attempt in range(REQUEST_MAX_RETRIES + 1):
        try:
            raw = yf.Ticker(symbol).history(
                period=settings["period"],
                interval=settings["interval"],
                auto_adjust=True,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except Exception as exc:  # noqa: BLE001 — yfinance raises many unrelated types
            if _is_rate_limit_error(exc):
                raise RateLimitError(symbol, type(exc).__name__) from exc
            logger.warning("yfinance error for %s: %s", symbol, type(exc).__name__)
            last_error = DataFetchError(symbol, type(exc).__name__)
            _backoff(attempt)
            continue

        if raw is None or raw.empty:
            # Unknown / delisted ticker, or no data for this range. Not retried,
            # so a typo does not make the user wait.
            raise NoDataError(symbol, "yfinance returned no data")
        return raw

    raise last_error or DataFetchError(symbol, "yfinance failed")


# ----------------------------------------------------------------------------
# Fetching + caching
# ----------------------------------------------------------------------------
def _fetch_uncached(symbol: str, market: str, timeframe: str) -> pd.DataFrame:
    """Download, normalize and size-check one symbol (no caching)."""
    _reserve_upstream_slot(symbol)
    if market == MARKET_CRYPTO:
        frame = _binance_to_frame(_fetch_binance_raw(symbol, timeframe), symbol)
    else:
        frame = _normalize_frame(_fetch_yfinance_raw(symbol, timeframe), symbol)

    needed = required_candles()
    if len(frame) < needed:
        raise InsufficientDataError(available=len(frame), required=needed)
    return frame


# Market data is public, so one cache shared by all sessions is safe and saves
# API calls. Exceptions are never cached, so a failure is retried on the next
# click. `max_entries` bounds memory on small hosts.
@st.cache_data(ttl=CACHE_TTL_SECONDS, max_entries=256, show_spinner=False)
def _fetch_cached(symbol: str, market: str, timeframe: str) -> pd.DataFrame:
    return _fetch_uncached(symbol, market, timeframe)


def fetch_ohlcv(
    symbol: str,
    market: str = DEFAULT_MARKET,
    timeframe: str = DEFAULT_TIMEFRAME,
) -> pd.DataFrame:
    """Fetch OHLCV candles for one symbol (cached for CACHE_TTL_SECONDS).

    Inputs are normalized BEFORE the cache lookup, so "btcusdt " and "BTCUSDT"
    share one cache entry.
    """
    market = _validate_market(market)
    clean_symbol = normalize_symbol(symbol, market)
    clean_timeframe = validate_timeframe(market, timeframe)
    return _fetch_cached(clean_symbol, market, clean_timeframe)


# ----------------------------------------------------------------------------
# Multi-symbol scan
# ----------------------------------------------------------------------------
@dataclass
class ScanData:
    """Result of fetching several symbols: partial success is normal."""

    frames: Dict[str, pd.DataFrame] = field(default_factory=dict)
    errors: Dict[str, Exception] = field(default_factory=dict)
    skipped: List[str] = field(default_factory=list)  # dropped by the symbol cap

    @property
    def systemic_error(self) -> Optional[Exception]:
        """First error that affects every symbol (blocked / rate-limited)."""
        for exc in self.errors.values():
            if isinstance(exc, SYSTEMIC_ERRORS):
                return exc
        return None


def fetch_many(
    symbols: Sequence[str],
    market: str = DEFAULT_MARKET,
    timeframe: str = DEFAULT_TIMEFRAME,
    progress_callback: Optional[Callable[[int, int], None]] = None,
    max_symbols: int = MAX_SYMBOLS_PER_SCAN,
) -> ScanData:
    """Fetch many symbols one by one; one bad symbol never stops the rest.

    If a systemic error occurs (Binance blocked / rate limited), the scan stops
    early and the remaining symbols receive the same error without any further
    requests. `progress_callback(done, total)` is called after each symbol.
    """
    result = ScanData()
    market = _validate_market(market)

    # Normalize, de-duplicate (keeping order) and apply the cap.
    wanted: List[str] = []
    for raw_symbol in symbols:
        try:
            clean = normalize_symbol(raw_symbol, market)
        except InvalidSymbolError as exc:
            result.errors[str(raw_symbol).strip()[:30]] = exc
            continue
        if clean not in wanted:
            wanted.append(clean)
    result.skipped = wanted[max_symbols:]
    wanted = wanted[:max_symbols]

    total = len(wanted)
    for done, symbol in enumerate(wanted, start=1):
        try:
            result.frames[symbol] = fetch_ohlcv(symbol, market, timeframe)
        except SYSTEMIC_ERRORS as exc:
            for remaining in wanted[done - 1 :]:
                result.errors[remaining] = exc
            if progress_callback:
                progress_callback(total, total)
            break
        except (DataFetchError, InsufficientDataError) as exc:
            result.errors[symbol] = exc
        if progress_callback:
            progress_callback(done, total)

    return result
