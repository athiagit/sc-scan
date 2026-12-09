"""
market_extras.py — Fear & Greed Index and Real News Sentiment.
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

@st.cache_data(ttl=1800) # ৩০ মিনিট ক্যাশ থাকবে
def get_news_sentiment(symbol: str):
    """
    CryptoCompare API থেকে আসল নিউজ আনা হচ্ছে (কোনো API Key লাগে না)।
    """
    # শুধু ক্রিপ্টোর জন্য কাজ করবে
    if "USDT" not in symbol:
        return "নিউট্রাল ⚪", "স্টক মার্কেটের জন্য নিউজ ফিচারটি পরবর্তী আপডেটে আসছে।"
    
    base_coin = symbol.replace("USDT", "")
    
    try:
        # ফ্রি নিউজ API (CryptoCompare)
        url = f"https://min-api.cryptocompare.com/data/v2/news/?lang=EN&categories={base_coin}"
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            articles = data.get("Data", [])
            
            if not articles:
                return "নিউট্রাল ⚪", "সাম্প্রতিক কোনো খবর পাওয়া যায়নি।"
            
            # প্রথম ৫টি খবরের টাইটেল ও বডি নিয়ে সেন্টিমেন্ট এনালাইসিস
            text_corpus = ""
            for article in articles[:5]:
                text_corpus += (article.get("title", "") + " " + article.get("body", "")).lower()
            
            # সহজ কীওয়ার্ড ভিত্তিক সেন্টিমেন্ট অ্যানালাইসিস
            positive_words = ["surge", "bullish", "gain", "up", "high", "record", "approve", "launch", "partnership", "adopt", "positive"]
            negative_words = ["crash", "bearish", "drop", "down", "low", "hack", "ban", "sec", "lawsuit", "negative", "plunge", "fall"]
            
            pos_count = sum(text_corpus.count(word) for word in positive_words)
            neg_count = sum(text_corpus.count(word) for word in negative_words)
            
            # সর্বশেষ খবরের হেডলাইন
            latest_headline = articles[0].get("title", "No Title")
            news_url = articles[0].get("url", "#")
            
            if pos_count > neg_count + 2:
                sentiment = "পজিটিভ 🟢"
                summary = f"সাম্প্রতিক খবরগুলো ইতিবাচক। সর্বশেষ: [{latest_headline}]({news_url})"
            elif neg_count > pos_count + 2:
                sentiment = "নেগেটিভ 🔴"
                summary = f"সাম্প্রতিক খবরগুলো নেতিবাচক। সর্বশেষ: [{latest_headline}]({news_url})"
            else:
                sentiment = "নিউট্রাল ⚪"
                summary = f"খবরগুলো মিশ্র বা নিরপেক্ষ। সর্বশেষ: [{latest_headline}]({news_url})"
                
            return sentiment, summary
            
    except Exception as e:
        pass
        
    return "নিউট্রাল ⚪", "নিউজ সার্ভারে সমস্যা হচ্ছে, কিছুক্ষণ পর চেষ্টা করুন।"
