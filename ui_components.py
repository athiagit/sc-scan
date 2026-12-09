"""
ui_components.py — everything the user sees.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import pandas as pd
import streamlit as st

from ai_analyzer import AIAnalysis, AIStatus, enabled_providers, get_ai_status
from analysis import AnalysisResult, signal_from_score
from config import (
    APP_ICON, APP_VERSION, BENGALI_FONT_CSS, CRYPTO_TIMEFRAMES, DEFAULT_CRYPTO_SYMBOLS,
    DEFAULT_LANG, DEFAULT_MARKET, DEFAULT_STOCK_SYMBOLS, DEFAULT_TIMEFRAME, MARKET_CRYPTO,
    MARKETS, MAX_SYMBOLS_PER_SCAN, REPO_URL, RSI_OVERBOUGHT, RSI_OVERSOLD, SIGNAL_BUY,
    SIGNAL_NEUTRAL, SIGNAL_SELL, STOCK_TIMEFRAMES, SUPPORTED_LANGS,
)
from secrets_manager import provider_config, user_key_state_name
from translations import get_lang, t
from market_extras import fetch_fear_and_greed, get_news_sentiment

@dataclass(frozen=True)
class Settings:
    market: str
    timeframe: str
    symbols: Tuple[str, ...]
    skip_open_candle: bool
    provider: Optional[str]
    ai_status: AIStatus

@dataclass
class ScanState:
    market: str
    timeframe: str
    results: List[AnalysisResult]
    errors: List[Tuple[str, Dict[str, str]]]
    skipped: List[str]
    requested: int
    seconds: float
    finished_at: datetime

_SPLIT_RE = re.compile(r"[,\s;]+")

def parse_custom_symbols(text: str, limit: int = MAX_SYMBOLS_PER_SCAN * 2) -> List[str]:
    if not isinstance(text, str):
        return []
    tokens = [tok.strip().upper() for tok in _SPLIT_RE.split(text) if tok.strip()]
    return tokens[:limit]

def merge_symbols(selected: Sequence[str], custom: Sequence[str]) -> Tuple[str, ...]:
    seen: List[str] = []
    for symbol in [*selected, *custom]:
        symbol = str(symbol).strip().upper()
        if symbol and symbol not in seen:
            seen.append(symbol)
    return tuple(seen)

def format_price(value: Optional[float]) -> str:
    if value is None or pd.isna(value):
        return "—"
    absolute = abs(value)
    if absolute >= 1000:
        return f"{value:,.2f}"
    if absolute >= 1:
        return f"{value:,.4f}"
    return f"{value:.8f}"

def format_time(moment: datetime) -> str:
    try:
        from zoneinfo import ZoneInfo
        local = moment.astimezone(ZoneInfo("Asia/Dhaka"))
        return local.strftime("%Y-%m-%d %H:%M") + " (UTC+6)"
    except Exception:
        return moment.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M") + " (UTC)"

def _columns() -> Dict[str, str]:
    return {
        "symbol": t("col_symbol"), "price": t("col_price"), "change": t("col_change"),
        "rsi": t("col_rsi"), "macd": t("col_macd"), "sma": t("col_sma"),
        "signal": t("col_signal"), "score": t("col_score"), "reasons": t("reasons"),
    }

_SIGNAL_EMOJI = {SIGNAL_BUY: "🟢", SIGNAL_SELL: "🔴", SIGNAL_NEUTRAL: "⚪"}

def build_results_frame(results: Sequence[AnalysisResult]) -> pd.DataFrame:
    c = _columns()
    rows = []
    for r in results:
        rows.append({
            c["symbol"]: r.symbol, c["price"]: r.price, c["change"]: r.change_pct,
            c["rsi"]: r.rsi, c["macd"]: r.macd_hist, c["sma"]: r.sma_slow,
            c["signal"]: f"{_SIGNAL_EMOJI.get(r.signal, '')} {t(r.signal_key)}".strip(),
            c["score"]: r.score, c["reasons"]: " • ".join(t(reason.key) for reason in r.reasons),
        })
    frame = pd.DataFrame(rows, columns=list(c.values()))
    for key in ("price", "change", "rsi", "macd", "sma"):
        frame[c[key]] = pd.to_numeric(frame[c[key]], errors="coerce")
    return frame

_GREEN_BG = "background-color: rgba(34, 197, 94, 0.25)"
_RED_BG = "background-color: rgba(239, 68, 68, 0.25)"
_GRAY_BG = "background-color: rgba(148, 163, 184, 0.18)"
_GREEN_TEXT = "color: #16a34a"
_RED_TEXT = "color: #dc2626"
_SIGNAL_CSS = {SIGNAL_BUY: _GREEN_BG, SIGNAL_SELL: _RED_BG, SIGNAL_NEUTRAL: _GRAY_BG}

def _sign_color(value) -> str:
    if value is None or pd.isna(value) or value == 0: return ""
    return _GREEN_TEXT if value > 0 else _RED_TEXT

def _rsi_color(value) -> str:
    if value is None or pd.isna(value): return ""
    if value < RSI_OVERSOLD: return _GREEN_BG
    if value > RSI_OVERBOUGHT: return _RED_BG
    return ""

def _map_cells(styler, func: Callable, subset: List[str]):
    mapper = getattr(styler, "map", None) or styler.applymap
    return mapper(func, subset=subset)

def style_results_frame(frame: pd.DataFrame):
    c = _columns()
    def signal_cells(row: pd.Series) -> List[str]:
        css = _SIGNAL_CSS[signal_from_score(int(row[c["score"]]))]
        return [css if name in (c["signal"], c["score"]) else "" for name in row.index]
    styler = frame.style.format({
        c["price"]: format_price, c["sma"]: format_price, c["change"]: lambda v: f"{v:+.2f}%",
        c["rsi"]: "{:.1f}", c["macd"]: "{:+.4g}", c["score"]: "{:+d}",
    }, na_rep="—")
    styler = _map_cells(styler, _sign
