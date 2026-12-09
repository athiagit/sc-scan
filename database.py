"""
database.py — PostgreSQL database for Neon (Streamlit Cloud).
"""
import streamlit as st
import hashlib

# Streamlit-এর st.connection ব্যবহার করে Neon-এর সাথে সংযোগ
# আমাদের secrets.toml-এ [connections.neon] নামে URL থাকতে হবে
conn = st.connection("neon", type="sql")

def init_db():
    """ডেটাবেস এবং টেবিল তৈরি করে (যদি আগে থেকে না থাকে)।"""
    with conn.session as session:
        # ইউজার টেবিল
        session.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        # ওয়াচলিস্ট টেবিল
        session.execute("""
            CREATE TABLE IF NOT EXISTS watchlist (
                id SERIAL PRIMARY KEY,
                email TEXT NOT NULL,
                symbol TEXT NOT NULL,
                UNIQUE(email, symbol),
                FOREIGN KEY(email) REFERENCES users(email)
            );
        """)
        session.commit()

def hash_password(password: str) -> str:
    """পাসওয়ার্ড হ্যাশ করে (সরাসরি পাসওয়ার্ড সেভ করে না)।"""
    return hashlib.sha256(password.encode()).hexdigest()

def register_user(email: str, password: str) -> bool:
    """নতুন ইউজার রেজিস্ট্রেশন করে। সফল হলে True, ইমেইল থাকলে False।"""
    email = email.lower().strip()
    try:
        with conn.session as session:
            session.execute(
                "INSERT INTO users (email, password_hash) VALUES (:email, :password_hash)",
                {"email": email, "password_hash": hash_password(password)}
            )
            session.commit()
        return True
    except Exception: # Unique constraint violation
        return False

def login_user(email: str, password: str) -> bool:
    """ইউজার লগইন চেক করে। সঠিক হলে True।"""
    email = email.lower().strip()
    try:
        result = conn.query(
            "SELECT password_hash FROM users WHERE email = :email",
            params={"email": email},
            ttl=0
        )
        if not result.empty:
            stored_hash = result.iloc[0]["password_hash"]
            if stored_hash == hash_password(password):
                return True
    except Exception:
        pass
    return False

def add_to_watchlist_db(email: str, symbol: str) -> bool:
    """ডেটাবেসে ওয়াচলিস্টে সিম্বল যোগ করে।"""
    email = email.lower().strip()
    symbol = symbol.upper()
    try:
        with conn.session as session:
            session.execute(
                "INSERT INTO watchlist (email, symbol) VALUES (:email, :symbol)",
                {"email": email, "symbol": symbol}
            )
            session.commit()
        return True
    except Exception: # Unique constraint violation
        return False 

def remove_from_watchlist_db(email: str, symbol: str):
    """ডেটাবেস থেকে ওয়াচলিস্টের সিম্বল মুছে ফেলে।"""
    email = email.lower().strip()
    symbol = symbol.upper()
    with conn.session as session:
        session.execute(
            "DELETE FROM watchlist WHERE email = :email AND symbol = :symbol",
            {"email": email, "symbol": symbol}
        )
        session.commit()

def get_watchlist_db(email: str) -> list:
    """ডেটাবেস থেকে ইউজারের ওয়াচলিস্ট আনে।"""
    email = email.lower().strip()
    try:
        result = conn.query(
            "SELECT symbol FROM watchlist WHERE email = :email ORDER BY id DESC",
            params={"email": email},
            ttl=0
        )
        return result["symbol"].tolist()
    except Exception:
        return []
