from __future__ import annotations
import logging
import time
import traceback
from datetime import datetime, timezone
from typing import Dict, List, Tuple
from urllib.parse import quote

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
st.set_page_config(page_title=t("app_title"), page_icon=APP_ICON,
                   layout="wide", initial_sidebar_state="collapsed")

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
        bar.progress(done / total if total else 1.0, text=f"{t('scanning')} ({done}/{total})")

    data = fetch_many(settings.symbols, settings.market, settings.timeframe, progress_callback=on_progress)
    bar.empty()
    results, analysis_errors = analyze_all(data.frames, skip_last_candle=settings.skip_open_candle)
    return ui.ScanState(
        market=settings.market, timeframe=settings.timeframe, results=sort_results(results),
        errors=_collect_errors(data, analysis_errors), skipped=list(data.skipped),
        requested=len(settings.symbols), seconds=time.monotonic() - started,
        finished_at=datetime.now(timezone.utc),
    )


def _scan_allowed() -> bool:
    """Guest limits + per-minute limit. Counters change only when a scan really starts."""
    limiter = ui.rate_limiter()
    guest = not st.user.is_logged_in
    if guest and st.session_state["guest_scans"] >= ui.GUEST_SCAN_LIMIT:
        st.error(t("guest_limit_hit"))
        return False
    if guest and not limiter.allow("scan:guest:global", ui.GUEST_SCAN_GLOBAL, 3600):
        st.error(t("guest_scan_busy"))
        return False
    if not limiter.allow("scan:" + ui.identity(), ui.SCAN_LIMIT_PER_MINUTE, 60):
        st.error(t("too_many_requests"))
        return False
    if guest:
        st.session_state["guest_scans"] += 1
    return True


def render_home_page():
    settings = ui.render_home_controls()

    if st.button(t("scan_btn_home"), type="primary", key="scan_btn_home"):
        if not settings.symbols:
            st.warning(t("no_symbols"))
        elif _scan_allowed():
            try:
                st.session_state[SCAN_KEY] = run_scan(settings)
            except Exception as exc:
                logger.error("Scan failed: %s", type(exc).__name__)
                st.error(t("error_generic"))

    scan = st.session_state.get(SCAN_KEY)

    if scan and scan.results:
        col_table, col_chart = st.columns([1.1, 1])
        with col_table:
            ui.render_scan(scan)
        with col_chart:
            st.markdown("### 📊 TradingView চার্ট" if get_lang() == "bn" else "### 📊 TradingView Chart")
            top_symbol = scan.results[0].symbol
            ui.render_tradingview_chart(top_symbol)
            if scan.market == "crypto":
                binance_url = f"https://www.binance.com/en/trade/{quote(top_symbol.replace('USDT', '_USDT'), safe='_')}?type=spot"
                st.link_button(
                    f"🛒 {top_symbol} বাইন্যান্সে ট্রেড করুন" if get_lang() == "bn"
                    else f"🛒 Trade {top_symbol} on Binance",
                    binance_url, use_container_width=True,
                )
            else:
                yahoo_url = f"https://finance.yahoo.com/quote/{quote(top_symbol, safe='')}"
                st.link_button(
                    f"🛒 {top_symbol} Yahoo Finance-এ দেখুন" if get_lang() == "bn"
                    else f"🛒 View {top_symbol} on Yahoo Finance",
                    yahoo_url, use_container_width=True,
                )
    else:
        ui.render_scan(None)

    ui.render_ai_analysis(scan)

    if scan:
        ui.render_extra_features(scan)

    tabs = st.tabs([
        "📊 কয়েন ডিটেইলস" if get_lang() == "bn" else "📊 Coin Details",
        "🎯 রিস্ক ক্যালকুলেটর" if get_lang() == "bn" else "🎯 Risk Calculator",
        "💼 সোশ্যাল ট্রেডিং" if get_lang() == "bn" else "💼 Social Trading",
        "⭐ ওয়াচলিস্ট" if get_lang() == "bn" else "⭐ Watchlist",
        "📝 জার্নাল" if get_lang() == "bn" else "📝 Journal",
        "🔔 অ্যালার্ট" if get_lang() == "bn" else "🔔 Alerts",
        "🎯 পেপার ট্রেডিং" if get_lang() == "bn" else "🎯 Paper Trading",
        "🏆 লিডারবোর্ড" if get_lang() == "bn" else "🏆 Leaderboard",
    ])
    with tabs[0]:
        ui.render_coin_details()
    with tabs[1]:
        ui.render_risk_calculator()
    with tabs[2]:
        ui.render_social_trading()
    with tabs[3]:
        ui.render_watchlist_tab()
    with tabs[4]:
        ui.render_journal_tab()
    with tabs[5]:
        ui.render_alerts_tab()
    with tabs[6]:
        ui.render_paper_trading_tab()
    with tabs[7]:
        ui.render_leaderboard()


def main():
    ui.inject_styles()

    # Every page gets the left-top menu and right-top language/profile bar
    ui.render_menu_bar()
    ui.render_top_bar()

    # After Google OAuth: create user + accept terms if pending
    if st.user.is_logged_in:
        db.ensure_user(st.user.email)
        if st.session_state.get("terms_pending"):
            db.accept_terms(st.user.email)
            st.session_state.terms_pending = False

    # Logged in but terms not accepted → force acceptance page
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
    try:
        main()
    except Exception as exc:  # st.rerun()/st.stop() are BaseException subclasses and pass through
        # Never show a Python traceback to visitors; log the type and the call frames only
        # (the exception text can contain host names or credentials).
        logger.error("Unhandled %s at:\n%s", type(exc).__name__, "".join(traceback.format_tb(exc.__traceback__)))
        st.error(t("error_generic"))
