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
BINANCE_BASE_URLS = [
    "https://data-api.binance.vision",
    "https://api.binance.com",
]
BINANCE_KLINES_PATH = "/api/v3/klines"
BINANCE_KLINES_LIMIT = 500

REQUEST_TIMEOUT_SECONDS = 10
REQUEST_MAX_RETRIES = 2

CACHE_TTL_SECONDS = 120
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
SIGNAL_BUY = "buy"
SIGNAL_SELL = "sell"
SIGNAL_NEUTRAL = "neutral"

# Point-based scoring (analysis.py). Each indicator votes +points / -points / 0.
RSI_SCORE = 2
MACD_SCORE = 2
SMA_SCORE = 1

SIGNAL_BUY_THRESHOLD = 3
SIGNAL_SELL_THRESHOLD = -3
MACD_CROSS_LOOKBACK = 3

# ---------------------------------------------------------------------------
# AI Analyzer (premium)
# ---------------------------------------------------------------------------
AI_DEFAULT_PROVIDER = "gemini"
AI_PROVIDERS = {
    "gemini": {
        "label": "Google Gemini",
        "enabled": True,
        "default_model": "gemini-2.5-flash",
        "secret_name": "GEMINI_API_KEY",
        "env_var": "GEMINI_API_KEY",
        "key_url": "https://aistudio.google.com/app/apikey",
    },
    "openai": {
        "label": "OpenAI",
        "enabled": False,
        "default_model": None,
        "secret_name": "OPENAI_API_KEY",
        "env_var": "OPENAI_API_KEY",
    },
    "anthropic": {
        "label": "Anthropic Claude",
        "enabled": False,
        "default_model": None,
        "secret_name": "ANTHROPIC_API_KEY",
        "env_var": "ANTHROPIC_API_KEY",
    },
}

AI_REQUEST_TIMEOUT_SECONDS = 30
AI_MAX_CALLS_HOSTED_KEY = 5
AI_MAX_CALLS_USER_KEY = None
AI_MAX_SYMBOLS_PER_REQUEST = 10

# Extra configuration for UI quotas and limits
AI_QUOTA_LIMITED_SOURCES = ("secrets",)
AI_MAX_OUTPUT_TOKENS = 1024
AI_MAX_RESPONSE_CHARS = 4000
AI_MAX_RETRIES = 2
AI_TEMPERATURE = 0.3
