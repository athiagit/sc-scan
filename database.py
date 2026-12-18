"""
database.py — PostgreSQL database for Neon (Streamlit Cloud).

Security notes:
  * Every query is parameterised; emails are always normalised to lower case.
  * Errors are logged by type only and never shown to the user.
  * Telegram accounts are linked ONLY through a one-time code that is generated
    while the user is logged in on the web app (see create_telegram_link_code).
  * API keys are stored encrypted only; if no Fernet key is configured, saving
    a key fails instead of silently storing it as plain text.
"""
import hashlib
import hmac
import logging
import math
import os
import re
import secrets

import pandas as pd
import streamlit as st
from sqlalchemy import text

log = logging.getLogger("sc_scan.db")

conn = st.connection("neon", type="sql")

SYMBOL_RE = re.compile(r"^[A-Z0-9.\-=^]{1,20}$")
TRADE_TYPES = ("BUY", "SELL")
ALERT_CONDITIONS = ("above", "below")

# Telegram link code: no I, L, O, 0, 1 (easy to misread). bot.py uses the SAME alphabet/length.
LINK_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
LINK_CODE_LENGTH = 8
LINK_CODE_TTL_MINUTES = 10


def _norm_email(email) -> str:
    return (email or "").strip().lower()


def _norm_symbol(symbol):
    """Upper-cased symbol if it is valid, else None."""
    s = (symbol or "").strip().upper()
    return s if SYMBOL_RE.match(s) else None


def _positive(value) -> bool:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return False
    return math.isfinite(v) and v > 0


def _empty() -> pd.DataFrame:
    return pd.DataFrame()


def _log_err(where: str, exc: Exception) -> None:
    # Only the exception type is logged: the message can contain host names or credentials.
    log.error("%s failed: %s", where, type(exc).__name__)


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
                    chat_id TEXT PRIMARY KEY, email TEXT NOT NULL,
                    verified BOOLEAN NOT NULL DEFAULT FALSE
                );
            """))
            session.execute(text("""
                CREATE TABLE IF NOT EXISTS telegram_link_codes (
                    code_hash TEXT PRIMARY KEY, email TEXT NOT NULL,
                    expires_at TIMESTAMPTZ NOT NULL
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
            # Links created before this migration (email-only /link) are NOT trusted:
            # existing rows get verified = FALSE and the owner must re-link with a code.
            session.execute(text("ALTER TABLE telegram_links ADD COLUMN IF NOT EXISTS verified BOOLEAN NOT NULL DEFAULT FALSE"))
            session.commit()
    except Exception as e:
        _log_err("init_db", e)
        st.error("ডেটাবেস চালু করা যায়নি। কিছুক্ষণ পর আবার চেষ্টা করুন। / Database could not be started. Please try again shortly.")


def hash_password(password: str) -> str:
    """Legacy helper (Google login is the only login now). Not used for new secrets."""
    return hashlib.sha256(password.encode()).hexdigest()


_LEGACY_PLACEHOLDER_HASH = hashlib.sha256(b"google_user_placeholder").hexdigest()


def register_user(email: str, password: str) -> bool:
    email = _norm_email(email)
    if not email:
        return False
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
    email = _norm_email(email)
    if not email:
        return
    try:
        result = conn.query(
            "SELECT email FROM users WHERE email = :email",
            params={"email": email}, ttl=0,
        )
        if result.empty:
            # Random, never-revealed password: Google users cannot be logged in by password.
            register_user(email, secrets.token_urlsafe(32))
    except Exception as e:
        _log_err("ensure_user", e)


def login_user(email: str, password: str) -> bool:
    """Legacy password login (unused by the app). Accounts created through Google can never use it."""
    email = _norm_email(email)
    try:
        result = conn.query(
            "SELECT password_hash FROM users WHERE email = :email",
            params={"email": email}, ttl=0,
        )
        if not result.empty:
            stored = str(result.iloc[0]["password_hash"])
            if stored == _LEGACY_PLACEHOLDER_HASH:
                return False
            return hmac.compare_digest(stored, hash_password(password))
    except Exception as e:
        _log_err("login_user", e)
    return False


def add_to_watchlist_db(email: str, symbol: str) -> bool:
    email, symbol = _norm_email(email), _norm_symbol(symbol)
    if not email or not symbol:
        return False
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO watchlist (email, symbol) VALUES (:email, :symbol)"),
                            {"email": email, "symbol": symbol})
            session.commit()
        return True
    except Exception:
        return False


def remove_from_watchlist_db(email: str, symbol: str):
    email, symbol = _norm_email(email), (symbol or "").strip().upper()
    try:
        with conn.session as session:
            session.execute(text("DELETE FROM watchlist WHERE email = :email AND symbol = :symbol"),
                            {"email": email, "symbol": symbol})
            session.commit()
    except Exception as e:
        _log_err("remove_from_watchlist_db", e)


def get_watchlist_db(email: str) -> list:
    try:
        result = conn.query("SELECT symbol FROM watchlist WHERE email = :email ORDER BY id DESC",
                            params={"email": _norm_email(email)}, ttl=0)
        return result["symbol"].tolist()
    except Exception as e:
        _log_err("get_watchlist_db", e)
        return []


def add_journal_entry(email, symbol, trade_type, price, notes):
    email, symbol = _norm_email(email), _norm_symbol(symbol)
    trade_type = (trade_type or "").strip().upper()
    if not email or not symbol or trade_type not in TRADE_TYPES or not _positive(price):
        return False
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO journal (email, symbol, trade_type, price, notes) VALUES (:email, :symbol, :trade_type, :price, :notes)"),
                            {"email": email, "symbol": symbol, "trade_type": trade_type,
                             "price": float(price), "notes": (notes or "").strip()[:2000]})
            session.commit()
        return True
    except Exception as e:
        _log_err("add_journal_entry", e)
        return False


def get_journal_entries(email):
    try:
        return conn.query("SELECT * FROM journal WHERE email = :email ORDER BY created_at DESC",
                          params={"email": _norm_email(email)}, ttl=0)
    except Exception as e:
        _log_err("get_journal_entries", e)
        return _empty()


def subscribe_newsletter(email):
    email = _norm_email(email)
    if not email:
        return False
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO newsletter (email) VALUES (:email) ON CONFLICT DO NOTHING"),
                            {"email": email})
            session.commit()
        return True
    except Exception as e:
        _log_err("subscribe_newsletter", e)
        return False


def add_alert(email, symbol, target_price, condition):
    email, symbol = _norm_email(email), _norm_symbol(symbol)
    if not email or not symbol or condition not in ALERT_CONDITIONS or not _positive(target_price):
        return False
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO alerts (email, symbol, target_price, condition) VALUES (:email, :symbol, :target_price, :condition)"),
                            {"email": email, "symbol": symbol, "target_price": float(target_price), "condition": condition})
            session.commit()
        return True
    except Exception as e:
        _log_err("add_alert", e)
        return False


def get_alerts(email):
    try:
        return conn.query("SELECT * FROM alerts WHERE email = :email ORDER BY created_at DESC",
                          params={"email": _norm_email(email)}, ttl=0)
    except Exception as e:
        _log_err("get_alerts", e)
        return _empty()


def remove_alert(email, alert_id):
    try:
        with conn.session as session:
            session.execute(text("DELETE FROM alerts WHERE email = :email AND id = :id"),
                            {"email": _norm_email(email), "id": int(alert_id)})
            session.commit()
    except Exception as e:
        _log_err("remove_alert", e)


def get_all_subscribers():
    try:
        return conn.query("SELECT email FROM newsletter ORDER BY email ASC", ttl=0)
    except Exception as e:
        _log_err("get_all_subscribers", e)
        return _empty()


def add_paper_trade(email, symbol, trade_type, price, quantity):
    email, symbol = _norm_email(email), _norm_symbol(symbol)
    trade_type = (trade_type or "").strip().upper()
    if (not email or not symbol or trade_type not in TRADE_TYPES
            or not _positive(price) or not _positive(quantity)):
        return False
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO paper_trades (email, symbol, trade_type, price, quantity) VALUES (:email, :symbol, :trade_type, :price, :quantity)"),
                            {"email": email, "symbol": symbol, "trade_type": trade_type,
                             "price": float(price), "quantity": float(quantity)})
            session.commit()
        return True
    except Exception as e:
        _log_err("add_paper_trade", e)
        return False


def get_paper_trades(email):
    try:
        return conn.query("SELECT * FROM paper_trades WHERE email = :email ORDER BY created_at DESC",
                          params={"email": _norm_email(email)}, ttl=0)
    except Exception as e:
        _log_err("get_paper_trades", e)
        return _empty()


def add_public_trade(email, symbol, trade_type, price):
    email, symbol = _norm_email(email), _norm_symbol(symbol)
    trade_type = (trade_type or "").strip().upper()
    if not email or not symbol or trade_type not in TRADE_TYPES or not _positive(price):
        return False
    try:
        with conn.session as session:
            session.execute(text("INSERT INTO public_trades (email, symbol, trade_type, price) VALUES (:email, :symbol, :trade_type, :price)"),
                            {"email": email, "symbol": symbol, "trade_type": trade_type, "price": float(price)})
            session.commit()
        return True
    except Exception as e:
        _log_err("add_public_trade", e)
        return False


def _mask_email(email: str) -> str:
    """so***@gmail.com -> 'so***' only; the domain is hidden too."""
    local = (email or "").split("@", 1)[0]
    return (local[:2] if len(local) > 2 else local[:1]) + "***"


def _public_name(display_name, email) -> str:
    name = display_name if isinstance(display_name, str) else ""
    name = name.strip()[:40]
    return name if name else _mask_email(email)


def get_public_trades(limit=20):
    """Public trades for EVERYONE (guests included): the e-mail address is never returned."""
    try:
        limit = max(1, min(int(limit), 100))
        df = conn.query(
            "SELECT p.email, u.display_name, p.symbol, p.trade_type, p.price, p.created_at "
            "FROM public_trades p LEFT JOIN users u ON LOWER(u.email) = LOWER(p.email) "
            "ORDER BY p.created_at DESC LIMIT :limit",
            params={"limit": limit}, ttl=0,
        )
        if df.empty:
            return _empty()
        df["trader"] = [_public_name(n, e) for n, e in zip(df["display_name"], df["email"])]
        return df[["trader", "symbol", "trade_type", "price", "created_at"]]
    except Exception as e:
        _log_err("get_public_trades", e)
        return _empty()


# ---------------------------------------------------------------------------
# Telegram linking (one-time code created while logged in on the web app)
# ---------------------------------------------------------------------------
def _hash_link_code(code: str) -> str:
    # The code is 40 random bits and short-lived, so a plain SHA-256 of it is enough.
    return hashlib.sha256(code.strip().upper().encode()).hexdigest()


def create_telegram_link_code(email: str):
    """Create a fresh single-use code for this (logged-in) user. Returns the code or None."""
    email = _norm_email(email)
    if not email:
        return None
    code = "".join(secrets.choice(LINK_CODE_ALPHABET) for _ in range(LINK_CODE_LENGTH))
    try:
        with conn.session as session:
            session.execute(text("DELETE FROM telegram_link_codes WHERE email = :email OR expires_at < NOW()"),
                            {"email": email})
            # The TTL is a code constant (int), never user input, so it is safe to place in the SQL text.
            session.execute(
                text("INSERT INTO telegram_link_codes (code_hash, email, expires_at) "
                     f"VALUES (:h, :email, NOW() + INTERVAL '{int(LINK_CODE_TTL_MINUTES)} minutes')"),
                {"h": _hash_link_code(code), "email": email},
            )
            session.commit()
        return code
    except Exception as e:
        _log_err("create_telegram_link_code", e)
        return None


def count_telegram_links(email: str) -> int:
    try:
        r = conn.query("SELECT COUNT(*) AS n FROM telegram_links WHERE LOWER(email) = :email AND verified = TRUE",
                       params={"email": _norm_email(email)}, ttl=0)
        return int(r.iloc[0]["n"])
    except Exception as e:
        _log_err("count_telegram_links", e)
        return 0


def remove_telegram_links(email: str) -> bool:
    """Let the account owner revoke every Telegram chat linked to this e-mail."""
    try:
        with conn.session as session:
            session.execute(text("DELETE FROM telegram_links WHERE LOWER(email) = :email"),
                            {"email": _norm_email(email)})
            session.execute(text("DELETE FROM telegram_link_codes WHERE email = :email"),
                            {"email": _norm_email(email)})
            session.commit()
        return True
    except Exception as e:
        _log_err("remove_telegram_links", e)
        return False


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
        # Never fall back to storing a secret as plain text.
        raise RuntimeError("encryption key not configured")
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
            params={"email": _norm_email(email)}, ttl=0,
        )
        if not result.empty:
            r = result.iloc[0]
            return {
                "display_name": r.get("display_name"),
                "gemini_api_key": r.get("gemini_api_key"),
                "terms_accepted_at": r.get("terms_accepted_at"),
            }
    except Exception as e:
        _log_err("get_user_profile", e)
    return {"display_name": None, "gemini_api_key": None, "terms_accepted_at": None}


def set_display_name(email: str, name: str) -> bool:
    try:
        with conn.session as session:
            session.execute(text("UPDATE users SET display_name = :name WHERE email = :email"),
                            {"name": name.strip()[:80], "email": _norm_email(email)})
            session.commit()
        return True
    except Exception as e:
        _log_err("set_display_name", e)
        return False


def save_gemini_api_key(email: str, api_key: str) -> bool:
    try:
        with conn.session as session:
            session.execute(text("UPDATE users SET gemini_api_key = :k WHERE email = :email"),
                            {"k": encrypt_secret(api_key.strip()), "email": _norm_email(email)})
            session.commit()
        return True
    except Exception as e:  # includes "encryption key not configured"
        _log_err("save_gemini_api_key", e)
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
                            {"email": _norm_email(email)})
            session.commit()
        return True
    except Exception as e:
        _log_err("accept_terms", e)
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
                            {"email": _norm_email(email), "msg": (message or "").strip()[:2000]})
            session.commit()
        return True
    except Exception as e:
        _log_err("add_support_message", e)
        return False


def get_support_messages(only_open: bool = False):
    try:
        if only_open:
            return conn.query("SELECT * FROM support_messages WHERE status = 'open' ORDER BY created_at DESC", ttl=0)
        return conn.query("SELECT * FROM support_messages ORDER BY created_at DESC", ttl=0)
    except Exception as e:
        _log_err("get_support_messages", e)
        return _empty()


def get_my_support_messages(email: str):
    try:
        return conn.query("SELECT * FROM support_messages WHERE email = :email ORDER BY created_at DESC",
                          params={"email": _norm_email(email)}, ttl=0)
    except Exception as e:
        _log_err("get_my_support_messages", e)
        return _empty()


def resolve_support_message(msg_id: int) -> bool:
    try:
        with conn.session as session:
            session.execute(text("UPDATE support_messages SET status = 'resolved' WHERE id = :id"),
                            {"id": int(msg_id)})
            session.commit()
        return True
    except Exception as e:
        _log_err("resolve_support_message", e)
        return False
