from __future__ import annotations
import logging
import time
from datetime import datetime, timezone
from typing import Dict, List, Tuple

import streamlit as st
import plotly.graph_objects as go
import pandas as pd

import ui_components as ui
from analysis import analyze_all, sort_results
from config import APP_ICON
from data_fetcher import describe_error, fetch_many, fetch_ohlcv
from translations import get_lang, t
import database as db

logger = logging.getLogger(__name__)

ui.init_state()
st.set_page_config(page_title=t("app_title"), page_icon=APP_ICON, layout="wide", initial_sidebar_state="collapsed")

SCAN_KEY = "scan"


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
        bar.progress(done / total if total else 1.0, text=f"স্ক্যান হচ্ছে... ({done}/{total})")

    data = fetch_many(settings.symbols, settings.market, settings.timeframe, progress_callback=on_progress)
    bar.empty()
    results, analysis_errors = analyze_all(data.frames, skip_last_candle=settings.skip_open_candle)
    return ui.ScanState(
        market=settings.market, timeframe=settings.timeframe, results=sort_results(results),
        errors=_collect_errors(data, analysis_errors), skipped=list(data.skipped),
        requested=len(settings.symbols), seconds=time.monotonic() - started,
        finished_at=datetime.now(timezone.utc),
    )


def render_home_page():
    settings = ui.render_home_controls()

    if st.button(t("scan_btn"), type="primary", key="scan_btn_home"):
        if not st.user.is_logged_in:
            if st.session_state["guest_scans"] >= 5:
                st.error("🔒 আপনি গেস্ট হিসেবে আপনার ৫টি স্ক্যানের লিমিট শেষ করেছেন। আরও স্ক্যান করতে লগইন করুন।")
            else:
                st.session_state["guest_scans"] += 1
                if not settings.symbols:
                    st.warning(t("no_symbols"))
                else:
                    st.session_state[SCAN_KEY] = run_scan(settings)
        else:
            if not settings.symbols:
                st.warning(t("no_symbols"))
            else:
                st.session_state[SCAN_KEY] = run_scan(settings)

    scan = st.session_state.get(SCAN_KEY)

    if scan and scan.results:
        col_table, col_chart = st.columns([1.1, 1])
        with col_table:
            ui.render_scan(scan)
        with col_chart:
            st.markdown("### 📊 TradingView চার্ট")
            top_symbol = scan.results[0].symbol
            ui.render_tradingview_chart(top_symbol)
            if scan.market == "crypto":
                binance_url = f"https://www.binance.com/en/trade/{top_symbol.replace('USDT', '_USDT')}?type=spot"
                st.link_button(f"🛒 {top_symbol} বাইন্যান্সে ট্রেড করুন", binance_url, use_container_width=True)
            else:
                yahoo_url = f"https://finance.yahoo.com/quote/{top_symbol}"
                st.link_button(f"🛒 {top_symbol} Yahoo Finance-এ দেখুন", yahoo_url, use_container_width=True)
    else:
        ui.render_scan(None)

    ui.render_ai_analysis(scan)

    if scan:
        ui.render_extra_features(scan)

    tab_details, tab_risk, tab_social, tab_watchlist, tab_journal, tab_alerts, tab_paper, tab_leaderboard = st.tabs([
        "📊 কয়েন ডিটেইলস", "🎯 রিস্ক ক্যালকুলেটর", "💼 সোশ্যাল ট্রেডিং",
        "⭐ ওয়াচলিস্ট", "📝 জার্নাল", "🔔 অ্যালার্ট", "🎯 পেপার ট্রেডিং", "🏆 লিডারবোর্ড",
    ])

    with tab_details:
        ui.render_coin_details()
    with tab_risk:
        ui.render_risk_calculator()
    with tab_social:
        ui.render_social_trading()
    with tab_watchlist:
        ui.render_watchlist_tab()
    with tab_journal:
        ui.render_journal_tab()
    with tab_alerts:
        ui.render_alerts_tab()
    with tab_paper:
        ui.render_paper_trading_tab()
    with tab_leaderboard:
        ui.render_leaderboard()


def main():
    ui.inject_styles()
    ui.render_top_bar()

    # After Google OAuth: save pending terms
    if st.user.is_logged_in:
        db.ensure_user(st.user.email)
        if st.session_state.get("terms_pending"):
            db.accept_terms(st.user.email)
            st.session_state.terms_pending = False

    # If logged in but terms not accepted → force acceptance page
    if st.user.is_logged_in and not db.terms_accepted(st.user.email):
        ui.render_terms_accept_page()
        ui.render_chatbot_fab()
        return

    page = st.session_state.get("page", "home")

    if page == "login":
        ui.render_login_page()
    elif page == "terms_read":
        ui.render_terms_read_page()
    elif page == "profile":
        ui.render_profile()
    elif page == "helpdesk":
        ui.render_helpdesk()
    elif page == "support":
        ui.render_support()
    elif page == "privacy":
        ui.render_privacy()
    elif page == "developer":
        ui.render_developer()
    elif page == "admin":
        ui.render_admin()
    else:
        render_home_page()

    ui.render_chatbot_fab()
    ui.render_footer()


if __name__ == "__main__":
    main()
