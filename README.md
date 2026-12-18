# 📈 SC Scan (One-Click Trading Dashboard)

SC Scan is an open-source, bilingual (Bengali/English) web app for retail traders. It gives one-click technical analysis for cryptocurrency (Binance public API) and stocks (Yahoo Finance via `yfinance`).

> Not financial advice. The signals are simple textbook rules (RSI, MACD, SMA) and have not been back-tested for profitability.

## Features
- **Market scan:** RSI, MACD and SMA votes combined into a Buy / Sell / Neutral score for many symbols at once.
- **Extras:** TradingView chart, Fear & Greed index, news sentiment (crypto), risk calculator, watchlist, journal, paper trading (demo money), public social trades.
- **AI:** a floating chat assistant (uses the app owner's Gemini key, rate-limited) and an AI analysis section that uses **your own** Gemini API key, stored encrypted.
- **Telegram bot** (separate repository): price alerts and a chat assistant.
- **Bilingual UI:** Bengali and English.
- The leaderboard shows demo data only.

## Run locally
1. `git clone https://github.com/athiagit/sc-scan.git`
2. `pip install -r requirements.txt` (developers: `requirements-dev.txt`)
3. Create `.streamlit/secrets.toml` (see below; this file must never be committed).
4. `streamlit run app.py`

## Secrets (Streamlit Cloud → Settings → Secrets)
Replace every placeholder with your own value. Never paste real values into GitHub.

```toml
[connections.neon]
type = "sql"
url = "postgresql+psycopg://USER:PASSWORD@HOST/DBNAME?sslmode=require"

[auth]                      # Google sign-in (st.login)
redirect_uri = "https://YOUR-APP.streamlit.app/oauth2callback"
cookie_secret = "LONG_RANDOM_STRING"
client_id = "GOOGLE_CLIENT_ID"
client_secret = "GOOGLE_CLIENT_SECRET"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"

[gemini]                    # key used by the floating chat assistant
api_key = "YOUR_GEMINI_API_KEY"

[encryption]                # encrypts users' saved Gemini keys
fernet_key = "GENERATED_FERNET_KEY"
```

Create a Fernet key once with:
`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
Keep it safe: if it is lost, saved user keys cannot be decrypted. If no key is configured, saving a user key is refused (it is never stored as plain text).

Fallback environment variables: `GEMINI_API_KEY`, `FERNET_KEY`.

## Deploying to Streamlit Cloud
1. Push the code to GitHub (never the secrets file).
2. On [share.streamlit.io](https://share.streamlit.io) create an app from this repository with main file `app.py`.
3. Add the secrets above, then deploy.

## Telegram linking (how it works)
1. Log in with Google and open the **Alerts** tab → **Link Telegram bot**.
2. Press **Generate link code**. The code works for 10 minutes and only once.
3. Send `/link YOUR_CODE` to the bot in a private chat.

Linking with an e-mail address alone is not possible, so nobody can attach your account to their Telegram by knowing your address.

## Security design (what the code does)
- Google OAuth for login; every database query is parameterised and scoped to the logged-in e-mail (stored in lower case).
- Public pages never show e-mail addresses (public trades show a display name or a masked name).
- Errors are logged by type only and visitors see a generic message; no tracebacks (`showErrorDetails = "none"`).
- Symbols are validated before they reach URLs, HTML or JavaScript.
- Rate limits protect the owner's Gemini key and the market-data providers; the guest scan limit is per browser session (a determined guest can reset it).
- These measures were checked with unit tests and code review. They are **not** an independent security audit.

## Project layout
`app.py` (pages) · `ui_components.py` (UI) · `database.py` (Neon/PostgreSQL) · `data_fetcher.py` (market data) · `indicators.py` + `analysis.py` (signals) · `market_extras.py` (Fear & Greed, news) · `translations.py` · `config.py`

## License
See `LICENSE`.
