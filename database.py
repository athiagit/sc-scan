"""
database.py — PostgreSQL database for Neon (Streamlit Cloud).
"""
import hashlib
import os

import streamlit as st
from sqlalchemy import text

conn = st.connection("neon", type="sql")


def init_db():
    try:
        with conn.session as session:
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY, email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS watchlist (
                    id SERIAL PRIMARY KEY, email TEXT NOT NULL, symbol TEXT NOT NULL,
                    UNIQUE(email, symbol), FOREIGN KEY(email) REFERENCES users(email)
                );
            """))
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS journal (
                    id SERIAL PRIMARY KEY, email TEXT NOT NULL, symbol TEXT NOT NULL,
                    trade_type TEXT NOT NULL, price REAL NOT NULL, notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS newsletter (email TEXT PRIMARY KEY);
            """))
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS alerts (
                    id SERIAL PRIMARY KEY, email TEXT NOT NULL, symbol TEXT NOT NULL,
                    target_price REAL NOT NULL, condition TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS paper_trades (
                    id SERIAL PRIMARY KEY, email TEXT NOT NULL, symbol TEXT NOT NULL,
                    trade_type TEXT NOT NULL, price REAL NOT NULL, quantity REAL NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS telegram_links (
                    chat_id TEXT PRIMARY KEY, email TEXT NOT NULL
                );
            """))
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS public_trades (
                    id SERIAL PRIMARY KEY, email TEXT NOT NULL, symbol TEXT NOT NULL,
                    trade_type TEXT NOT NULL, price REAL NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS support_messages (
                    id SERIAL PRIMARY KEY, email TEXT NOT NULL, message TEXT NOT NULL,
                    status TEXT DEFAULT 'open',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            # Safe migrations
            session.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS display_name TEXT"))
            session.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS gemini_api_key TEXT"))
            session.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS terms_accepted_at TIMESTAMP"))
            session.commit()
    except Exception as e:
        st.error(f"ডেটাবেস ইনিশিয়ালাইজেশন এরর: {e}")


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def register_user(email: str, password: str) -> bool:
    email = email.lower().strip()
    try:
        with conn.session as session:
            session.execute(
                text("INSERT INTO users (email, password_hash) VALUES (:email, :password_hash)"),
                {"email": email, "password_hash": hash_password(password)},
            )
            session.commit()
        return True
    except Exception:
        return False


def ensure_user(email: str) -> None:
    email = (email or "").lower().strip()
    if not email:
        return
    try:
        result = conn.query(
            "SELECT email FROM users WHERE email = :email",
            params={"email": email}, ttl=0,
        )
        if result.empty:
            register_user(email, "google_user_placeholder")
    except Exception:
        pass


def login_user(email: str, password: str) -> bool:
    email = email.lower().strip()
    try:
        result = conn.query(
            "SELECT password_hash FROM users WHERE email = :email",
            params={"email": email}, ttl=0,
        )
        if not result.empty:
            return result.iloc[0]["password_hash"] == hash_password(password)
    except Exception:
        pass
    return False


def add_to_watchlist_db(email: str, symbol: str) -> bool:
    email, symbol = email.lower().strip(), symbol.upper()
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO watchlist (email, symbol) VALUES (:email, :symbol)"),
                            {"email": email, "symbol": symbol})
            session.commit()
        return True
    except Exception:
        return False


def remove_from_watchlist_db(email: str, symbol: str):
    email, symbol = email.lower().strip(), symbol.upper()
    try:
        with conn.session as session:
            session.execute(text("DELETE FROM watchlist WHERE email = :email AND symbol = :symbol"),
                            {"email": email, "symbol": symbol})
            session.commit()
    except Exception:
        pass


def get_watchlist_db(email: str) -> list:
    try:
        result = conn.query("SELECT symbol FROM watchlist WHERE email = :email ORDER BY id DESC",
                            params={"email": email.lower().strip()}, ttl=0)
        return result["symbol"].tolist()
    except Exception:
        return []


def add_journal_entry(email, symbol, trade_type, price, notes):
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO journal (email, symbol, trade_type, price, notes) VALUES (:email, :symbol, :trade_type, :price, :notes)"),
                            {"email": email, "symbol": symbol.upper(), "trade_type": trade_type, "price": price, "notes": notes})
            session.commit()
        return True
    except Exception:
        return False


def get_journal_entries(email):
    try:
        return conn.query("SELECT * FROM journal WHERE email = :email ORDER BY created_at DESC",
                          params={"email": email.lower().strip()}, ttl=0)
    except Exception:
        return []


def subscribe_newsletter(email):
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO newsletter (email) VALUES (:email) ON CONFLICT DO NOTHING"),
                            {"email": email.lower().strip()})
            session.commit()
        return True
    except Exception:
        return False


def add_alert(email, symbol, target_price, condition):
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO alerts (email, symbol, target_price, condition) VALUES (:email, :symbol, :target_price, :condition)"),
                            {"email": email, "symbol": symbol.upper(), "target_price": target_price, "condition": condition})
            session.commit()
        return True
    except Exception:
        return False


def get_alerts(email):
    try:
        return conn.query("SELECT * FROM alerts WHERE email = :email ORDER BY created_at DESC",
                          params={"email": email.lower().strip()}, ttl=0)
    except Exception:
        return []


def remove_alert(email, alert_id):
    try:
        with conn.session as session:
            session.execute(text("DELETE FROM alerts WHERE email = :email AND id = :id"),
                            {"email": email.lower().strip(), "id": alert_id})
            session.commit()
    except Exception:
        pass


def get_all_subscribers():
    try:
        return conn.query("SELECT email FROM newsletter ORDER BY email ASC", ttl=0)
    except Exception:
        return []


def add_paper_trade(email, symbol, trade_type, price, quantity):
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO paper_trades (email, symbol, trade_type, price, quantity) VALUES (:email, :symbol, :trade_type, :price, :quantity)"),
                            {"email": email, "symbol": symbol.upper(), "trade_type": trade_type, "price": price, "quantity": quantity})
            session.commit()
        return True
    except Exception:
        return False


def get_paper_trades(email):
    try:
        return conn.query("SELECT * FROM paper_trades WHERE email = :email ORDER BY created_at DESC",
                          params={"email": email.lower().strip()}, ttl=0)
    except Exception:
        return []


def add_public_trade(email, symbol, trade_type, price):
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO public_trades (email, symbol, trade_type, price) VALUES (:email, :symbol, :trade_type, :price)"),
                            {"email": email.lower().strip(), "symbol": symbol.upper(), "trade_type": trade_type, "price": price})
            session.commit()
        return True
    except Exception:
        return False


def get_public_trades(limit=20):
    try:
        return conn.query(f"SELECT email, symbol, trade_type, price, created_at FROM public_trades ORDER BY created_at DESC LIMIT {limit}", ttl=0)
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Encryption helpers (Fernet)
# ---------------------------------------------------------------------------
def _get_fernet():
    try:
        from cryptography.fernet import Fernet
    except ImportError:
        return None
    key = None
    try:
        key = st.secrets["encryption"]["fernet_key"]
    except Exception:
        key = os.environ.get("FERNET_KEY")
    if not key:
        return None
    try:
        return Fernet(key.encode() if isinstance(key, str) else key)
    except Exception:
        return None


def encryption_available() -> bool:
    return _get_fernet() is not None


def encrypt_secret(value: str) -> str:
    f = _get_fernet()
    if f is None:
        return "plain:" + value
    return f.encrypt(value.encode()).decode()


def decrypt_secret(stored: str):
    if not stored:
        return None
    if stored.startswith("plain:"):
        return stored[6:]
    f = _get_fernet()
    if f is None:
        return None
    try:
        return f.decrypt(stored.encode()).decode()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Profile / terms
# ---------------------------------------------------------------------------
def get_user_profile(email: str) -> dict:
    try:
        result = conn.query(
            "SELECT display_name, gemini_api_key, terms_accepted_at FROM users WHERE email = :email",
            params={"email": email.lower().strip()}, ttl=0,
        )
        if not result.empty:
            r = result.iloc[0]
            return {
                "display_name": r.get("display_name"),
                "gemini_api_key": r.get("gemini_api_key"),
                "terms_accepted_at": r.get("terms_accepted_at"),
            }
    except Exception:
        pass
    return {"display_name": None, "gemini_api_key": None, "terms_accepted_at": None}


def set_display_name(email: str, name: str) -> bool:
    try:
        with conn.session as session:
            session.execute(text("UPDATE users SET display_name = :name WHERE email = :email"),
                            {"name": name.strip()[:80], "email": email.lower().strip()})
            session.commit()
        return True
    except Exception:
        return False


def save_gemini_api_key(email: str, api_key: str) -> bool:
    try:
        with conn.session as session:
            session.execute(text("UPDATE users SET gemini_api_key = :k WHERE email = :email"),
                            {"k": encrypt_secret(api_key.strip()), "email": email.lower().strip()})
            session.commit()
        return True
    except Exception:
        return False


def get_gemini_api_key(email: str):
    prof = get_user_profile(email)
    return decrypt_secret(prof.get("gemini_api_key"))


def has_gemini_api_key(email: str) -> bool:
    return bool(get_user_profile(email).get("gemini_api_key"))


def accept_terms(email: str) -> bool:
    try:
        with conn.session as session:
            session.execute(text("UPDATE users SET terms_accepted_at = CURRENT_TIMESTAMP WHERE email = :email"),
                            {"email": email.lower().strip()})
            session.commit()
        return True
    except Exception:
        return False


def terms_accepted(email: str) -> bool:
    prof = get_user_profile(email)
    return prof.get("terms_accepted_at") is not None


# ---------------------------------------------------------------------------
# Support
# ---------------------------------------------------------------------------
def add_support_message(email: str, message: str) -> bool:
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO support_messages (email, message) VALUES (:email, :msg)"),
                            {"email": email.lower().strip(), "msg": message.strip()[:2000]})
            session.commit()
        return True
    except Exception:
        return False


def get_support_messages(only_open: bool = False):
    try:
        if only_open:
            return conn.query("SELECT * FROM support_messages WHERE status = 'open' ORDER BY created_at DESC", ttl=0)
        return conn.query("SELECT * FROM support_messages ORDER BY created_at DESC", ttl=0)
    except Exception:
        return []


def get_my_support_messages(email: str):
    try:
        return conn.query("SELECT * FROM support_messages WHERE email = :email ORDER BY created_at DESC",
                          params={"email": email.lower().strip()}, ttl=0)
    except Exception:
        return []


def resolve_support_message(msg_id: int) -> bool:
    try:
        with conn.session as session:
            session.execute(text("UPDATE support_messages SET status = 'resolved' WHERE id = :id"),
                            {"id": msg_id})
            session.commit()
        return True
    except Exception:
        return False
