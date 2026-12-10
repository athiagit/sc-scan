from __future__ import annotations
import logging
import time
from datetime import datetime, timezone
from typing import Dict, List, Tuple

import streamlit as st
import plotly.graph_objects as go
import pandas as pd

import ui_components as ui
from ai_analyzer import AIError, describe_ai_error, run_ai_analysis
from analysis import analyze_all, sort_results
from config import APP_ICON
from data_fetcher import describe_error, fetch_many, fetch_ohlcv
from secrets_manager import SecretsError
from translations import get_lang, t

logger = logging.getLogger(__name__)

ui.init_state()
st.set_page_config(page_title=t("app_title"), page_icon=APP_ICON, layout="wide", initial_sidebar_state="expanded")

SCAN_KEY = "scan"
AI_RESULT_KEY = "ai_result"
AI_ERROR_KEY = "ai_error_key"
AI_ERROR_DETAIL_KEY = "ai_error_detail"

def _collect_errors(data, analysis_errors):
    items = []
    systemic = data.systemic_error
    if systemic is not None: items.append(describe_error(systemic))
    for symbol, exc in data.errors.items():
        if exc is not systemic: items.append(describe_error(exc, symbol))
    for symbol, exc in analysis_errors.items(): items.append(describe_error(exc, symbol))
    return items

def run_scan(settings: ui.Settings) -> ui.ScanState:
    started = time.monotonic()
    bar = st.progress(0.0, text=t("scanning"))
    def on_progress(done, total): bar.progress(done / total if total else 1.0, text=f"স্ক্যান হচ্ছে... ({done}/{total})")
    data = fetch_many(settings.symbols, settings.market, settings.timeframe, progress_callback=on_progress)
    bar.empty()
    results, analysis_errors = analyze_all(data.frames, skip_last_candle=settings.skip_open_candle)
    return ui.ScanState(
        market=settings.market, timeframe=settings.timeframe, results=sort_results(results),
        errors=_collect_errors(data, analysis_errors), skipped=list(data.skipped),
        requested=len(settings.symbols), seconds=time.monotonic() - started,
        finished_at=datetime.now(timezone.utc),
    )

def run_ai(settings: ui.Settings, scan: ui.ScanState) -> None:
    result, error_key, error_detail = None, None, None
    try:
        with st.spinner(t("ai_analyzing")):
            result = run_ai_analysis(scan.results, lang=get_lang(), provider_id=settings.provider, market=scan.market, timeframe=scan.timeframe)
    except (AIError, SecretsError) as exc:
        error_key, params = describe_ai_error(exc)
        error_detail = params.get("error_detail")
    except Exception as exc: error_key = "error_generic"; error_detail = str(exc)
    st.session_state[AI_RESULT_KEY] = result
    st.session_state[AI_ERROR_KEY] = error_key
    st.session_state[AI_ERROR_DETAIL_KEY] = error_detail

def render_chart(symbol, market, timeframe):
    try:
        df = fetch_ohlcv(symbol, market, timeframe)
        fig = go.Figure(data=[go.Candlestick(
            x=df.index, open=df['open'], high=df['high'], low=df['low'], close=df['close'],
            increasing_line_color='#26a69a', decreasing_line_color='#ef5350'
        )])
        fig.update_layout(
            title=f"{symbol} ({timeframe})", template="plotly_dark", height=350, 
            margin=dict(l=0, r=0, t=40, b=0), paper_bgcolor='#151a24', plot_bgcolor='#151a24',
            xaxis=dict(showgrid=False, zeroline=False), yaxis=dict(showgrid=True, gridcolor='#2a3441', zeroline=False),
            xaxis_rangeslider_visible=False
        )
        st.plotly_chart(fig, use_container_width=True)
    except Exception as e: st.error(f"চার্ট লোড করা যায়নি: {e}")

def main():
    ui.inject_styles()
    ui.render_header()
    ui.render_auth_sidebar()
    settings = ui.render_sidebar()
    
    # নতুন ট্যাব সংযোজন
    tab_cryptocrypto
