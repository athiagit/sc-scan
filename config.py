"""
config.py — central, non-secret constants for SC Scan.

Rules:
- NO API keys or secrets in this file (it is committed to a public repo).
- Other modules import values from here instead of hardcoding them.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
APP_NAME = "SC Scan"
APP_ICON = "📈"
APP_VERSION = "0.1.0"
REPO_URL = "https://github.com/your-username/sc-scan"  # TODO: replace

# ---------------------------------------------------------------------------
# Language
# ---------------------------------------------------------------------------
DEFAULT_LANG = "bn"
SUPPORTED_LANGS = {
    "bn": "বাংলা",
    "en": "English",
}

# Font for Bengali. Applied only to text elements (NOT to every <span>),
# because Streamlit renders its icons through a font-based <span>, and
# overriding that would turn icons into plain text.
BENGALI_FONT_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&family=Noto+Sans+Bengali:wght@400;500;600;700&display=swap');

.stApp, .stMarkdown, .stMarkdown p, .stMarkdown li,
h1, h2, h3, h4, h5, h6, p, label, button, input, textarea,
[data-testid="stMetricLabel"], [data-testid="stCaptionContainer"],
[data-testid="stSidebar"] .stMarkdown {
    font-family: 'Hind Siliguri', 'Noto Sans Bengali', 'Kalpurush',
                 'Segoe UI', system-ui, sans-serif;
}
</style>
"""

# ---------------------------------------------------------------------------
# Markets
# ---------------------------------------------------------------------------
MARKET_CRYPTO = "crypto"
MARKET_STOCKS = "stocks"
MARKETS = (MARKET_CRYPTO, MARKET_STOCKS)
DEFAULT_MARKET = MARKET_CRYPTO

DEFAULT_CRYPTO_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    "ADAUSDT", "DOGEUSDT", "TRXUSDT", "AVAXUSDT", "LINKUSDT",
]

DEFAULT_STOCK_SYMBOLS = [
    "AAPL", "MSFT", "NVDA", "TSLA", "AMZN",
    "GOOGL", "META", "AMD", "NFLX", "JPM",
]

# Safety cap so one click cannot hammer the data providers.
MAX_SYMBOLS_PER_SCAN = 20

# ---------------------------------------------------------------------------
# Timeframes
# ---------------------------------------------------------------------------
# yfinance has no native 4h interval, so stocks get a shorter list.
CRYPTO_TIMEFRAMES = ["15m", "1h", "4h", "1d"]
STOCK_TIMEFRAMES = ["15m", "1h", "1d"]
DEFAULT_TIMEFRAME = "1h"

# yfinance: (interval, period). Period must respect yfinance's intraday limits
# (15m data is only available for roughly the last 60 days).
YF_TIMEFRAME_MAP = {
    "15m": {"interval": "15m", "period": "30d"},
    "1h": {"interval": "60m", "period": "60d"},
    "1d": {"interval": "1d", "period": "1y"},
}

# ---------------------------------------------------------------------------
# Data providers
# ---------------------------------------------------------------------------
# Order matters: the first URL that works is used.
# `data-api.binance.vision` serves PUBLIC market data only, and tends to work
# where `api.binance.com` is geo-blocked (e.g. some US-hosted servers).
# NOTE: verify this on the actual hosting platform before release.
BINANCE_BASE_URLS = [
    "https://data-api.binance.vision",
    "https://api.binance.com",
]
BINANCE_KLINES_PATH = "/api/v3/klines"
BINANCE_KLINES_LIMIT = 500  # candles per request (Binance max is 1000)

REQUEST_TIMEOUT_SECONDS = 10
REQUEST_MAX_RETRIES = 2

# Streamlit @st.cache_data time-to-live (seconds).
CACHE_TTL_SECONDS = 120

# Minimum candles needed so the slowest indicator (MACD slow + signal / SMA
# slow) produces a meaningful value.
MIN_CANDLES = 60

# ---------------------------------------------------------------------------
# Indicator parameters (free tier, rule-based)
# ---------------------------------------------------------------------------
RSI_PERIOD = 14
RSI_OVERSOLD = 30
RSI_OVERBOUGHT = 70

MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9

SMA_FAST = 20
SMA_SLOW = 50

# ---------------------------------------------------------------------------
# Signals
# ---------------------------------------------------------------------------
# Language-neutral signal identifiers. analysis.py returns these; the UI turns
# them into text with translations (key: "signal_<id>").
SIGNAL_BUY = "buy"
SIGNAL_SELL = "sell"
SIGNAL_NEUTRAL = "neutral"

# ---------------------------------------------------------------------------
# AI Analyzer (premium)
# ---------------------------------------------------------------------------
# ai_analyzer.py will look providers up here, so swapping the model later means
# adding/enabling an entry and a small provider class — not rewriting the app.
#
# `secret_name` is the key looked up in st.secrets, and `env_var` is the
# environment variable fallback. The key VALUE never lives in this file.
#
# TODO: check the provider's official model list before release; model names
# change often. Disabled providers are placeholders for the planned swap.
AI_DEFAULT_PROVIDER = "gemini"
AI_PROVIDERS = {
    "gemini": {
        "label": "Google Gemini",
        "enabled": True,
        "default_model": "gemini-2.5-flash",
        "secret_name": "GEMINI_API_KEY",
        "env_var": "GEMINI_API_KEY",
    },
    "openai": {
        "label": "OpenAI",
        "enabled": False,
        "default_model": None,  # choose when the provider class is written
        "secret_name": "OPENAI_API_KEY",
        "env_var": "OPENAI_API_KEY",
    },
    "anthropic": {
        "label": "Anthropic Claude",
        "enabled": False,
        "default_model": None,  # choose when the provider class is written
        "secret_name": "ANTHROPIC_API_KEY",
        "env_var": "ANTHROPIC_API_KEY",
    },
}

AI_REQUEST_TIMEOUT_SECONDS = 30

# Abuse protection. When the hosted app uses the OWNER's key (from Streamlit
# secrets), each session gets a small quota. A user who brings their own key
# is not limited by us (None = unlimited).
AI_MAX_CALLS_HOSTED_KEY = 5
AI_MAX_CALLS_USER_KEY = None

# Only compact numeric data is sent to the AI (never free text from outside),
# which also limits prompt-injection risk.
AI_MAX_SYMBOLS_PER_REQUEST = 10
