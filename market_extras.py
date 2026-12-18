"""
market_extras.py — Fear & Greed Index and Real News Sentiment.

Security notes:
  * Everything that comes from a third-party API (headline, URL, classification) is treated as
    untrusted text: it is cleaned, shortened and never placed into Markdown as-is.
  * Only http/https links are ever shown.
  * A failed request is never cached (the cached helpers raise; the public wrappers catch),
    so one network hiccup no longer shows "Neutral" for a whole hour.
"""
import logging
import re
from urllib.parse import urlparse

import requests
import streamlit as st

logger = logging.getLogger(__name__)

_FNG_FALLBACK = (50, "Neutral")
_NEWS_FAILED = ("নিউট্রাল ⚪", "নিউজ সার্ভারে সমস্যা হচ্ছে, কিছুক্ষণ পর চেষ্টা করুন।")

# Only the base coin of a validated crypto symbol is sent to the news API.
_COIN_RE = re.compile(r"^[A-Z0-9]{1,15}$")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]+")
_MD_SPECIAL_RE = re.compile(r"([\\`*_{}\[\]()#+\-.!|<>~])")
_WORD_RE = re.compile(r"[a-z']+")

# Whole words only: the old substring search counted "up" inside "update"/"startup",
# "low" inside "follow", "sec" inside "second" and so on.
_POSITIVE_WORDS = frozenset({
    "surge", "surges", "surged", "surging", "bullish", "gain", "gains", "gained", "up", "high", "highs",
    "record", "approve", "approves", "approved", "approval", "launch", "launches", "launched",
    "partnership", "partnerships", "adopt", "adopts", "adopted", "adoption", "positive", "rally", "rallies",
})
_NEGATIVE_WORDS = frozenset({
    "crash", "crashes", "crashed", "bearish", "drop", "drops", "dropped", "down", "low", "lows", "hack",
    "hacked", "hacks", "ban", "bans", "banned", "sec", "lawsuit", "lawsuits", "sued", "negative", "plunge",
    "plunges", "plunged", "fall", "falls", "fell", "falling",
})


def _clean_text(value, max_len: int = 120) -> str:
    """Plain, single-line, Markdown-safe text from an untrusted value."""
    text = _CONTROL_RE.sub(" ", str(value or "")).strip()
    text = text[:max_len]
    return _MD_SPECIAL_RE.sub(r"\\\1", text)


def _safe_http_url(value) -> str:
    """The URL if it is a plain http(s) link without characters that could break Markdown, else ''."""
    url = str(value or "").strip()
    if not url or len(url) > 500 or re.search(r"[\s()<>\[\]\"'\\`]", url):
        return ""
    try:
        parts = urlparse(url)
    except ValueError:
        return ""
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return ""
    return url


def _headline_markdown(title, url) -> str:
    safe_title = _clean_text(title) or "News"
    safe_url = _safe_http_url(url)
    return f"[{safe_title}]({safe_url})" if safe_url else safe_title


def _count_words(text: str, words: frozenset) -> int:
    return sum(1 for token in _WORD_RE.findall(text.lower()) if token in words)


# ---------------------------------------------------------------------------
# Fear & Greed
# ---------------------------------------------------------------------------
@st.cache_data(ttl=3600)  # 1 hour; raises on failure so that failures are NOT cached
def _fetch_fng():
    response = requests.get("https://api.alternative.me/fng/", timeout=10)
    if response.status_code != 200:
        raise RuntimeError("fng http status")
    item = response.json()["data"][0]
    value = int(item["value"])
    classification = _clean_text(item.get("value_classification"), 30)
    return max(0, min(100, value)), classification or "Neutral"


def fetch_fear_and_greed():
    """(value 0-100, label). Falls back to (50, 'Neutral') when the service is unreachable."""
    try:
        return _fetch_fng()
    except Exception as exc:
        logger.warning("Fear & Greed fetch failed: %s", type(exc).__name__)
        return _FNG_FALLBACK


# ---------------------------------------------------------------------------
# News sentiment
# ---------------------------------------------------------------------------
@st.cache_data(ttl=1800)  # 30 minutes; raises on failure so that failures are NOT cached
def _fetch_crypto_news(base_coin: str):
    response = requests.get(
        "https://min-api.cryptocompare.com/data/v2/news/",
        params={"lang": "EN", "categories": base_coin},
        timeout=10,
    )
    if response.status_code != 200:
        raise RuntimeError("news http status")
    articles = response.json().get("Data", [])
    if not isinstance(articles, list):
        raise RuntimeError("news shape")
    return [a for a in articles[:5] if isinstance(a, dict)]


def get_news_sentiment(symbol: str):
    """
    Real news from CryptoCompare (no API key needed). Returns (sentiment label, summary text).
    Crypto only; the summary may contain one safe Markdown link.
    """
    symbol = str(symbol or "").strip().upper()
    if "USDT" not in symbol:
        return "নিউট্রাল ⚪", "স্টক মার্কেটের জন্য নিউজ ফিচারটি পরবর্তী আপডেটে আসছে।"

    base_coin = symbol.replace("USDT", "")
    if not _COIN_RE.match(base_coin):
        return _NEWS_FAILED

    try:
        articles = _fetch_crypto_news(base_coin)
    except Exception as exc:
        logger.warning("News fetch failed: %s", type(exc).__name__)
        return _NEWS_FAILED

    if not articles:
        return "নিউট্রাল ⚪", "সাম্প্রতিক কোনো খবর পাওয়া যায়নি।"

    corpus = " ".join(f"{a.get('title', '')} {a.get('body', '')}" for a in articles)
    pos_count = _count_words(corpus, _POSITIVE_WORDS)
    neg_count = _count_words(corpus, _NEGATIVE_WORDS)
    latest = _headline_markdown(articles[0].get("title"), articles[0].get("url"))

    if pos_count > neg_count + 2:
        return "পজিটিভ 🟢", f"সাম্প্রতিক খবরগুলো ইতিবাচক। সর্বশেষ: {latest}"
    if neg_count > pos_count + 2:
        return "নেগেটিভ 🔴", f"সাম্প্রতিক খবরগুলো নেতিবাচক। সর্বশেষ: {latest}"
    return "নিউট্রাল ⚪", f"খবরগুলো মিশ্র বা নিরপেক্ষ। সর্বশেষ: {latest}"
