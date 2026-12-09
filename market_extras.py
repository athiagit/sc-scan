"""
market_extras.py — Fear & Greed Index and News Sentiment.
"""
import requests
import streamlit as st

@st.cache_data(ttl=3600) # ১ ঘণ্টা ক্যাশ থাকবে
def fetch_fear_and_greed():
    try:
        url = "https://api.alternative.me/fng/"
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            value = int(data['data'][0]['value'])
            classification = data['data'][0]['value_classification']
            return value, classification
    except Exception:
        pass
    return 50, "Neutral"

def get_news_sentiment(symbol: str):
    """
    ডেমো নিউজ সেন্টিমেন্ট (ভবিষ্যতে আসল API দিয়ে আপডেট করা যাবে)
    """
    if "USDT" in symbol:
        return "পজিটিভ 🟢", "বিটকয়েনের দাম বাড়ার সাথে সাথে অল্টকয়েনগুলোতে ইতিবাচক প্রবাহ দেখা যাচ্ছে।"
    else:
        return "নিউট্রাল ⚪", "মার্কেটে বড় কোনো পরিবর্তন নেই, ট্রেডাররা অপেক্ষা করছে।"
