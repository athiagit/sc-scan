"""
database.py — PostgreSQL database for Neon (Streamlit Cloud).
"""
import streamlit as st
import hashlib
from sqlalchemy import text

# Streamlit-এর st.connection ব্যবহার করে Neon-এর সাথে সংযোগ
conn = st.connection("neon", type="sql")

def init_db():
    """ডেটাবেস এবং টেবিল তৈরি করে (যদি আগে থেকে না থাকে)।"""
    try:
        with conn.session as session:
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS watchlist (
                    id SERIAL PRIMARY KEY,
                    email TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    UNIQUE(email, symbol),
                    FOREIGN KEY(email) REFERENCES users(email)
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
            session.execute(
                text("INSERT INTO users (email, password_hash) VALUES (:email, :password_hash)"),
                {"email": email, "password_hash": hash_password(password)}
            )
            session.commit()
        return True
    except Exception: 
        return False

def login_user(email: str, password: str) -> bool:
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
    except Exception as e:
        st.error(f"লগইন এরর: {e}")
    return False

def add_to_watchlist_db(email: str, symbol: str) -> bool:
    email = email.lower().strip()
    symbol = symbol.upper()
    try:
        with conn.session as session:
            session.execute(
                text("INSERT INTO watchlist (email, symbol) VALUES (:email, :symbol)"),
                {"email": email, "symbol": symbol}
            )
            session.commit()
        return True
    except Exception: 
        return False 

def remove_from_watchlist_db(email: str, symbol: str):
    email = email.lower().strip()
    symbol = symbol.upper()
    try:
        with conn.session as session:
            session.execute(
                text("DELETE FROM watchlist WHERE email = :email AND symbol = :symbol"),
                {"email": email, "symbol": symbol}
            )
            session.commit()
    except Exception as e:
        st.error(f"মুছে ফেলার সময় এরর: {e}")

def get_watchlist_db(email: str) -> list:
    email = email.lower().strip()
    try:
        result = conn.query(
            "SELECT symbol FROM watchlist WHERE email = :email ORDER BY id DESC",
            params={"email": email},
            ttl=0
        )
        return result["symbol"].tolist()
    except Exception as e:
        st.error(f"ওয়াচলিস্ট লোড করতে এরর: {e}")
        return []
