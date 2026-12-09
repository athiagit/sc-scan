from __future__ import annotations
import logging
import time
from datetime import datetime, timezone
from typing import Dict, List, Tuple
import streamlit as st
import ui_components as ui
from ai_analyzer import AIError, describe_ai_error, run_ai_analysis
from analysis import analyze_all, sort_results
from config import APP_ICON
from data_fetcher import describe_error, fetch_many
from secrets_manager import SecretsError
from translations import get_lang, t
import plotly.graph_objects as go
import pandas as pd

logger = logging.getLogger(__name__)

ui.init_state()
st.set_page_config(page_title=t("app_title"), page_icon=APP_ICON, layout="wide", initial_sidebar_state="collapsed")

SCAN_KEY = "scan"
AI_RESULT_KEY = "ai_result"
AI_ERROR_KEY = "ai_error_key"

def _collect_errors(data, analysis_errors):
    items = []
    systemic = data.systemic_error
    if systemic is not None:
        items.append(describe_error(systemic))
    for symbol, exc in data.errors.items():
        if exc is not systemic:
            items.append(describe_error(exc, symbol))
    for symbol, exc in analysis_errors.items():
        items.append(describe_error(exc, symbol))
    return items

def run_scan(settings: ui.Settings) -> ui.ScanState:
    started = time.monotonic()
    bar = st.progress(0.0, text=t("scanning"))
    def on_progress(done, total):
        bar.progress(done / total if total else 1.0, text=t("scanning"))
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
    result, error_key = None, None
    try:
        with st.spinner(t("ai_analyzing")):
            result = run_ai_analysis(scan.results, lang=get_lang(), provider_id=settings.provider, market=scan.market, timeframe=scan.timeframe)
    except (AIError, SecretsError) as exc:
        error_key, _ = describe_ai_error(exc)
    except Exception as exc:
        error_key = "error_generic"
    st.session_state[AI_RESULT_KEY] = result
    st.session_state[AI_ERROR_KEY] = error_key

def render_chart(symbol, timeframe):
    # Plotly ডেমো চার্ট
    fig = go.Figure(data=[go.Candlestick(x=['Mon', 'Tue', 'Wed', 'Thu', 'Fri'],
                    open=[100, 110, 105, 120, 115], high=[115, 115, 120, 125, 125],
                    low=[95, 105, 100, 115, 110], close=[110, 105, 120, 115, 125])])
    fig.update_layout(title=f"{symbol} ({timeframe})", template="plotly_dark", height=300, margin=dict(l=0, r=0, t=30, b=0))
    st.plotly_chart(fig, use_container_width=True)

def main():
    ui.inject_styles()
    ui.render_header()
    
    # ট্যাব তৈরি করা (HTML মকআপের মতো)
    tab1, tab2, tab3 = st.tabs([t("market_crypto"), t("market_stocks"), "Watchlist"])
    
    with tab1:
        settings = ui.render_sidebar() # সাইডবার শুধু ট্যাবের ভেতরে লোড হবে
        
        if st.button(t("scan_btn"), type="primary", key="scan_btn_crypto"):
            if not settings.symbols:
                st.warning(t("no_symbols"))
            else:
                st.session_state[SCAN_KEY] = run_scan(settings)
                st.session_state[AI_RESULT_KEY] = None
                st.session_state[AI_ERROR_KEY] = None

        scan = st.session_state.get(SCAN_KEY)
        
        # চার্ট দেখানো (যদি স্ক্যান করা থাকে)
        if scan and scan.results:
            col1, col2 = st.columns([1, 2])
            with col1:
                ui.render_scan(scan)
            with col2:
                render_chart(scan.results[0].symbol, scan.timeframe)
        else:
            ui.render_scan(None)

        ai_clicked = ui.render_ai_panel(scan, settings.ai_status, st.session_state.get(AI_RESULT_KEY), st.session_state.get(AI_ERROR_KEY))
        if ai_clicked and scan is not None and settings.provider:
            run_ai(settings, scan)
            st.rerun()

    with tab2:
        st.info("ইউএস স্টক ফিচারটি পরবর্তী আপডেটে আসছে।")
    with tab3:
        st.info("ওয়াচলিস্ট ফিচারটি পরবর্তী আপডেটে আসছে।")

    ui.render_footer()

main()
