"""
config.py — central, non-secret constants for SC Scan.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
APP_NAME = "SC Scan"
APP_ICON = "📈"
APP_VERSION = "0.1.0"
REPO_URL = "https://github.com/athiagit/sc-scan"

# ---------------------------------------------------------------------------
# Language
# ---------------------------------------------------------------------------
DEFAULT_LANG = "bn"
SUPPORTED_LANGS = {
    "bn": "বাংলা",
    "en": "English",
}

BENGALI_FONT_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&family=Noto+Sans+Bengali:wght@400;500;600;700&display=swap');
.stApp, .stMarkdown, .stMarkdown p, .stMarkdown li, h1, h2, h3, h4, h5, h6, p, label, button, input, textarea, [data-testid="stMetricLabel"], [data-testid="stCaptionContainer"], [data-testid="stSidebar"] .stMarkdown {
    font-family: 'Hind Siliguri', 'Noto Sans Bengali', 'Kalpurush', 'Segoe UI', system-ui, sans-serif;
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

# ১০০টি জনপ্রিয় ক্রিপ্টো
DEFAULT_CRYPTO_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "TRXUSDT", "AVAXUSDT", "LINKUSDT",
    "DOTUSDT", "MATICUSDT", "LTCUSDT", "SHIBUSDT", "UNIUSDT", "ATOMUSDT", "XLMUSDT", "BCHUSDT", "NEARUSDT", "APTUSDT",
    "FILUSDT", "LDOUSDT", "ARBUSDT", "OPUSDT", "IMXUSDT", "HBARUSDT", "INJUSDT", "SUIUSDT", "SEIUSDT", "TIAUSDT",
    "RNDRUSDT", "GRTUSDT", "FTMUSDT", "ALGOUSDT", "AAVEUSDT", "MKRUSDT", "SANDUSDT", "MANAUSDT", "AXSUSDT", "GALAUSDT",
    "THETAUSDT", "EGLDUSDT", "FLOWUSDT", "CHZUSDT", "CRVUSDT", "SNXUSDT", "COMPUSDT", "ZECUSDT", "DASHUSDT", "ETCUSDT"
]

# ১০০টি বিশ্বখ্যাত গ্লোবাল কোম্পানি (US, UK, Japan, Germany, China, India ইত্যাদি)
DEFAULT_STOCK_SYMBOLS = [
    # US Tech
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA", "AVGO", "ORCL", "ADBE",
    # US Finance & Healthcare
    "JPM", "V", "MA", "BAC", "WFC", "JNJ", "UNH", "PFE", "MRK", "ABT",
    # US Retail & Consumer
    "WMT", "PG", "KO", "PEP", "COST", "MCD", "NKE", "HD", "DIS", "NFLX",
    # UK (London Stock Exchange - .L)
    "HSBA.L", "BP.L", "SHEL.L", "AZN.L", "GSK.L", "ULVR.L", "RIO.L", "BATS.L", "LLOY.L", "BARC.L",
    # Japan (Tokyo Stock Exchange - .T)
    "7203.T", "6758.T", "8306.T", "9984.T", "6861.T", "9432.T", "6098.T", "4063.T", "8035.T", "7974.T",
    # Germany (XETRA - .DE)
    "SAP.DE", "SIE.DE", "ALV.DE", "MRK.DE", "DTE.DE", "BAS.DE", "BMW.DE", "MBG.DE", "VOW3.DE", "BAYN.DE",
    # China & Hong Kong (HKEX - .HK)
    "0700.HK", "9988.HK", "0939.HK", "3690.HK", "2318.HK", "1810.HK", "0005.HK", "0388.HK", "1211.HK", "2020.HK",
    # India (NSE - .NS)
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS", "HINDUNILVR.NS", "SBIN.NS", "BHARTIARTL.NS", "ITC.NS", "LT.NS",
    # Europe & Others
    "MC.PA", "LVMH.PA", "OR.PA", "TTE.PA", "NESN.SW", "ROG.SW", "NOVN.SW", "UBSG.SW", "NOVO-B.CO", "MAERSK-B.CO",
    # Canada & Australia
    "SHOP.TO", "RY.TO", "TD.TO", "ENB.TO", "CNR.TO", "BHP.AX", "CBA.AX", "CSL.AX", "NAB.AX", "WBC.AX"
]

MAX_SYMBOLS_PER_SCAN = 100

# ---------------------------------------------------------------------------
# Timeframes
# ---------------------------------------------------------------------------
CRYPTO_TIMEFRAMES = ["15m", "1h", "4h", "1d"]
STOCK_TIMEFRAMES = ["15m", "1h", "1d"]
DEFAULT_TIMEFRAME = "1h"

YF_TIMEFRAME_MAP = {
    "15m": {"interval": "15m", "period": "30d"},
    "1h": {"interval": "60m", "period": "60d"},
    "1d": {"interval": "1d", "period": "1y"},
}

# ---------------------------------------------------------------------------
# Data providers
# ---------------------------------------------------------------------------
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
# Indicator parameters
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
# Signals & Scoring
# ---------------------------------------------------------------------------
SIGNAL_BUY = "buy"
SIGNAL_SELL = "sell"
SIGNAL_NEUTRAL = "neutral"

RSI_SCORE = 2
MACD_SCORE = 2
SMA_SCORE = 1
SIGNAL_BUY_THRESHOLD = 3
SIGNAL_SELL_THRESHOLD = -3
MACD_CROSS_LOOKBACK = 3

# ---------------------------------------------------------------------------
# AI Analyzer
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
}

AI_REQUEST_TIMEOUT_SECONDS = 30
AI_MAX_CALLS_HOSTED_KEY = 5
AI_MAX_CALLS_USER_KEY = None
AI_MAX_SYMBOLS_PER_REQUEST = 10
AI_QUOTA_LIMITED_SOURCES = ("secrets",)
AI_MAX_OUTPUT_TOKENS = 1024
AI_MAX_RESPONSE_CHARS = 4000
AI_MAX_RETRIES = 2
AI_TEMPERATURE = 0.3
