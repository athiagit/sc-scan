# 📈 SC Scan (One-Click Trading Dashboard)

SC Scan is an open-source, bilingual (Bengali/English) web application designed for retail traders. It provides one-click technical analysis for Cryptocurrency (via Binance API) and US Stocks (via Yahoo Finance). 

## Features
- **Live Market Data:** Fetches real-time crypto and stock data.
- **Rule-Based Analysis (Free):** Calculates RSI, MACD, and SMA to generate Buy/Sell/Neutral signals.
- **AI Analyzer (Premium):** Integrates Google Gemini AI for deep market insights.
- **Bilingual UI:** Fully responsive interface in both Bengali and English.
- **Secure:** Strict API key management and user privacy.

## 🚀 How to Run Locally
1. Clone the repository:
   `git clone https://github.com/your-username/sc-scan.git`
2. Install dependencies:
   `pip install -r requirements.txt`
3. Run the app:
   `streamlit run app.py`

## ☁️ Deploying to Streamlit Cloud
1. Push your code to a public GitHub repository.
2. Go to [share.streamlit.io](https://share.streamlit.io) and connect your GitHub account.
3. Select this repository and set the main file path to `app.py`.
4. **Important:** In Streamlit Cloud settings -> Secrets, add your Gemini API key like this:
   ```toml
   GEMINI_API_KEY = "your_api_key_here"
