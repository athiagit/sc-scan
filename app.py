"""
app.py — SC Scan entry point.   Run with:  streamlit run app.py

Flow:  sidebar settings -> [Scan] -> data_fetcher -> analysis -> session_state -> UI
                                  -> [AI]   -> ai_analyzer   -> session_state -> UI

Streamlit re-runs this whole script on EVERY interaction (changing the language,
typing an API key, ...). To keep those cheap:
  - the data download + analysis happen only inside the Scan button handler;
  - their result is stored in st.session_state["scan"] and merely re-drawn on
    later runs;
  - the AI answer is stored in st.session_state["ai_result"] the same way;
  - data_fetcher additionally caches downloads for CACHE_TTL_SECONDS.
"""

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

logger = logging.getLogger(__name__)

# The language must exist before the first widget, and set_page_config must be
# the first rendering call of every run.
ui.init_state()
st.set_page_config(page_title=t("app_title"), page_icon=APP_ICON, layout="wide")

SCAN_KEY = "scan"
AI_RESULT_KEY = "ai_result"
AI_ERROR_KEY = "ai_error_key"


# ----------------------------------------------------------------------------
# Scan
# ----------------------------------------------------------------------------
def _collect_errors(data, analysis_errors) -> List[Tuple[str, Dict[str, str]]]:
    """Turn exceptions into language-neutral (translation_key, params) pairs.

    Stored this way, the messages are translated at DISPLAY time, so switching the
    language after a scan still shows them in the right language.
    """
    items: List[Tuple[str, Dict[str, str]]] = []
    systemic = data.systemic_error
    if systemic is not None:  # blocked / rate-limited: say it once, not per symbol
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

    def on_progress(done: int, total: int) -> None:
        bar.progress(done / total if total else 1.0, text=t("scanning"))

    data = fetch_many(
        settings.symbols, settings.market, settings.timeframe, progress_callback=on_progress
    )
    bar.empty()

    results, analysis_errors = analyze_all(data.frames, skip_last_candle=settings.skip_open_candle)
    return ui.ScanState(
        market=settings.market,
        timeframe=settings.timeframe,
        results=sort_results(results),
        errors=_collect_errors(data, analysis_errors),
        skipped=list(data.skipped),
        requested=len(settings.symbols),
        seconds=time.monotonic() - started,
        finished_at=datetime.now(timezone.utc),
    )


# ----------------------------------------------------------------------------
# AI
# ----------------------------------------------------------------------------
def run_ai(settings: ui.Settings, scan: ui.ScanState) -> None:
    """Run the AI analysis and store the outcome; never raises to the user."""
    result, error_key = None, None
    try:
        with st.spinner(t("ai_analyzing")):
            result = run_ai_analysis(
                scan.results,
                lang=get_lang(),
                provider_id=settings.provider,
                market=scan.market,
                timeframe=scan.timeframe,
            )
    except (AIError, SecretsError) as exc:
        error_key, _ = describe_ai_error(exc)
    except Exception as exc:  # noqa: BLE001 — last line of defence at the UI boundary
        # Only the exception TYPE is logged, never its text or a traceback.
        logger.error("Unexpected AI failure: %s", type(exc).__name__)
        error_key = "error_generic"

    st.session_state[AI_RESULT_KEY] = result
    st.session_state[AI_ERROR_KEY] = error_key


# ----------------------------------------------------------------------------
# Page
# ----------------------------------------------------------------------------
def main() -> None:
    ui.inject_styles()
    ui.render_header()
    settings = ui.render_sidebar()

    if st.button(t("scan_btn"), type="primary", key="scan_btn"):
        if not settings.symbols:
            st.warning(t("no_symbols"))
        else:
            st.session_state[SCAN_KEY] = run_scan(settings)
            # The old AI answer described the old scan.
            st.session_state[AI_RESULT_KEY] = None
            st.session_state[AI_ERROR_KEY] = None

    scan = st.session_state.get(SCAN_KEY)
    ui.render_scan(scan)

    ai_clicked = ui.render_ai_panel(
        scan,
        settings.ai_status,
        st.session_state.get(AI_RESULT_KEY),
        st.session_state.get(AI_ERROR_KEY),
    )
    if ai_clicked and scan is not None and settings.provider:
        run_ai(settings, scan)
        st.rerun()  # refresh the sidebar's "calls left" and show the stored answer

    ui.render_footer()


main()
