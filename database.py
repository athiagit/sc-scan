"""
database.py — PostgreSQL database for Neon (Streamlit Cloud).
"""
import streamlit as st
import hashlib
from sqlalchemy import text

conn = st.connection("neon", type="sql")

def init_db():
    try:
        with conn.session as session:
            # ১. ইউজার টেবিল
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY, email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            # ২. ওয়াচলিস্ট
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS watchlist (
                    id SERIAL PRIMARY KEY, email TEXT NOT NULL, symbol TEXT NOT NULL,
                    UNIQUE(email, symbol), FOREIGN KEY(email) REFERENCES users(email)
                );
            """))
            # ৩. জার্নাল
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS journal (
                    id SERIAL PRIMARY KEY, email TEXT NOT NULL, symbol TEXT NOT NULL,
                    trade_type TEXT NOT NULL, price REAL NOT NULL, notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            # ৪. নিউজলেটার
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS newsletter (email TEXT PRIMARY KEY);
            """))
            # ৫. অ্যালার্ট
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS alerts (
                    id SERIAL PRIMARY KEY, email TEXT NOT NULL, symbol TEXT NOT NULL,
                    target_price REAL NOT NULL, condition TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            # ৬. পেপার ট্রেডিং
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS paper_trades (
                    id SERIAL PRIMARY KEY, email TEXT NOT NULL, symbol TEXT NOT NULL,
                    trade_type TEXT NOT NULL, price REAL NOT NULL, quantity REAL NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            # ৭. টেলিগ্রাম লিংক
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS telegram_links (
                    chat_id TEXT PRIMARY KEY, email TEXT NOT NULL
                );
            """))
            # ৮. পাবলিক ট্রেড (সোশ্যাল ট্রেডিং)
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS public_trades (
                    id SERIAL PRIMARY KEY, email TEXT NOT NULL, symbol TEXT NOT NULL,
                    trade_type TEXT NOT NULL, price REAL NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            session.commit()
    except Exception as e:
        st.error(f"ডেটাবেস ইনিশিয়ালাইজেশন এরর: {e}")

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def register_user(email: str, password: str) -> bool:
    email = email.lower().strip()
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO users (email, password_hash) VALUES (:email, :password_hash)"), {"email": email, "password_hash": hash_password(password)})
            session.commit()
        return True
    except Exception: return False

def login_user(email: str, password: str) -> bool:
    email = email.lower().strip()
    try:
        result = conn.query("SELECT password_hash FROM users WHERE email = :email", params={"email": email}, ttl=0)
        if not result.empty: return result.iloc[0]["password_hash"] == hash_password(password)
    except Exception: pass
    return False

def add_to_watchlist_db(email: str, symbol: str) -> bool:
    email, symbol = email.lower().strip(), symbol.upper()
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO watchlist (email, symbol) VALUES (:email, :symbol)"), {"email": email, "symbol": symbol})
            session.commit()
        return True
    except Exception: return False 

def remove_from_watchlist_db(email: str, symbol: str):
    email, symbol = email.lower().strip(), symbol.upper()
    try:
        with conn.session as session:
            session.execute(text("DELETE FROM watchlist WHERE email = :email AND symbol = :symbol"), {"email": email, "symbol": symbol})
            session.commit()
    except Exception: pass

def get_watchlist_db(email: str) -> list:
    try:
        result = conn.query("SELECT symbol FROM watchlist WHERE email = :email ORDER BY id DESC", params={"email": email.lower().strip()}, ttl=0)
        return result["symbol"].tolist()
    except Exception: return []

def add_journal_entry(email, symbol, trade_type, price, notes):
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO journal (email, symbol, trade_type, price, notes) VALUES (:email, :symbol, :trade_type, :price, :notes)"), {"email": email, "symbol": symbol.upper(), "trade_type": trade_type, "price": price, "notes": notes})
            session.commit()
        return True
    except Exception: return False

def get_journal_entries(email):
    try:
        return conn.query("SELECT * FROM journal WHERE email = :email ORDER BY created_at DESC", params={"email": email.lower().strip()}, ttl=0)
    except Exception: return []

def subscribe_newsletter(email):
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO newsletter (email) VALUES (:email) ON CONFLICT DO NOTHING"), {"email": email.lower().strip()})
            session.commit()
        return True
    except Exception: return False

def add_alert(email, symbol, target_price, condition):
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO alerts (email, symbol, target_price, condition) VALUES (:email, :symbol, :target_price, :condition)"), {"email": email, "symbol": symbol.upper(), "target_price": target_price, "condition": condition})
            session.commit()
        return True
    except Exception: return False

def get_alerts(email):
    try:
        return conn.query("SELECT * FROM alerts WHERE email = :email ORDER BY created_at DESC", params={"email": email.lower().strip()}, ttl=0)
    except Exception: return []

def remove_alert(email, alert_id):
    try:
        with conn.session as session:
            session.execute(text("DELETE FROM alerts WHERE email = :email AND id = :id"), {"email": email.lower().strip(), "id": alert_id})
            session.commit()
    except Exception: pass

def get_all_subscribers():
    try:
        return conn.query("SELECT email FROM newsletter ORDER BY email ASC", ttl=0)
    except Exception: return []

def add_paper_trade(email, symbol, trade_type, price, quantity):
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO paper_trades (email, symbol, trade_type, price, quantity) VALUES (:email, :symbol, :trade_type, :price, :quantity)"), {"email": email, "symbol": symbol.upper(), "trade_type": trade_type, "price": price, "quantity": quantity})
            session.commit()
        return True
    except Exception: return False

def get_paper_trades(email):
    try:
        return conn.query("SELECT * FROM paper_trades WHERE email = :email ORDER BY created_at DESC", params={"email": email.lower().strip()}, ttl=0)
    except Exception: return []

# --- নতুন ফাংশন: পাবলিক ট্রেড ---
def add_public_trade(email, symbol, trade_type, price):
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO public_trades (email, symbol, trade_type, price) VALUES (:email, :symbol, :trade_type, :price)"), {"email": email.lower().strip(), "symbol": symbol.upper(), "trade_type": trade_type, "price": price})
            session.commit()
        return True
    except Exception: return False

def get_public_trades(limit=20):
    try:
        return conn.query(f"SELECT email, symbol, trade_type, price, created_at FROM public_trades ORDER BY created_at DESC LIMIT {limit}", ttl=0)
    except Exception: return []
