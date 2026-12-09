"""
secrets_manager.py — the ONLY place that reads AI API keys, plus the session quota.

Key lookup order (first match wins):
    1. User input   st.session_state["ai_user_key_<provider>"]  (sidebar text box)
    2. Streamlit    st.secrets["<secret_name>"]                  (hosted version)
    3. Environment  os.environ["<env_var>"]                      (local / Docker)

Security rules enforced here
----------------------------
- A key is NEVER logged, printed, or put in an exception message. `ResolvedKey`
  masks itself in repr()/str()/format(), so an accidental print() or f-string
  cannot leak it.
- Keys are stored per provider. A key typed for Gemini is never handed to any
  other provider.
- Keys are format-checked (letters, digits and `_ - . :` only). This also blocks
  header injection through a pasted newline.
- A malformed key typed by the user is rejected, NOT silently replaced by the
  hosted key (that would spend the owner's quota without the user noticing).
- Do not pass a key to st.cache_data / st.cache_resource: it would become part
  of the cache key and be shared with other sessions.

Quota
-----
The owner's ("hosted") key is limited per session (config.AI_MAX_CALLS_HOSTED_KEY);
a user's own key is not (config.AI_MAX_CALLS_USER_KEY). IMPORTANT: a session
counter is only a speed bump. Opening a new browser session resets it. The real
protection is a spending cap / quota on the provider's side (e.g. in Google
Cloud). Set one before publishing a hosted version.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

import streamlit as st

from config import (
    AI_MAX_CALLS_HOSTED_KEY,
    AI_MAX_CALLS_USER_KEY,
    AI_PROVIDERS,
    AI_QUOTA_LIMITED_SOURCES,
)

logger = logging.getLogger(__name__)

SOURCE_USER = "user"
SOURCE_SECRETS = "secrets"
SOURCE_ENV = "env"

QUOTA_STATE_KEY = "ai_calls_used_hosted"

# Real provider keys (Gemini "AIza...", OpenAI "sk-...", Anthropic "sk-ant-...")
# fit this. No whitespace/control characters, so nothing can be injected into a
# request header.
_KEY_RE = re.compile(r"^[A-Za-z0-9_\-.:]{10,300}$")


# ----------------------------------------------------------------------------
# Exceptions (each carries the translation key the UI should show)
# ----------------------------------------------------------------------------
class SecretsError(Exception):
    translation_key = "error_generic"


class InvalidKeyFormatError(SecretsError):
    """The key the user typed does not look like an API key."""

    translation_key = "ai_invalid_key"


class QuotaExceededError(SecretsError):
    """The session's AI quota for the hosted key is used up."""

    translation_key = "ai_quota_exceeded"


class UnknownProviderError(SecretsError):
    translation_key = "ai_provider_unavailable"


# ----------------------------------------------------------------------------
# Key container that cannot leak by accident
# ----------------------------------------------------------------------------
@dataclass(frozen=True, repr=False)
class ResolvedKey:
    """An API key and where it came from. Prints as '***'."""

    value: str = field(repr=False)
    source: str

    def __repr__(self) -> str:
        return f"ResolvedKey(source={self.source!r}, value='***')"

    __str__ = __repr__

    def __format__(self, spec: str) -> str:
        return format(repr(self), spec)


# ----------------------------------------------------------------------------
# Provider lookup
# ----------------------------------------------------------------------------
def provider_config(provider_id: str) -> Dict[str, Any]:
    """Return the config.AI_PROVIDERS entry for `provider_id`."""
    cfg = AI_PROVIDERS.get(provider_id) if isinstance(provider_id, str) else None
    if cfg is None:
        raise UnknownProviderError("unknown AI provider")
    return cfg


def user_key_state_name(provider_id: str) -> str:
    """Session-state name for the sidebar key box of this provider.

    The UI must use it as the widget key:
        st.text_input(..., type="password", key=user_key_state_name(pid))
    """
    return f"ai_user_key_{provider_id}"


# ----------------------------------------------------------------------------
# Key resolution
# ----------------------------------------------------------------------------
def _clean(raw: Any) -> Optional[str]:
    if not isinstance(raw, str):
        return None
    value = raw.strip()
    return value or None


def is_valid_key_format(key: str) -> bool:
    return bool(_KEY_RE.match(key))


def _read_streamlit_secret(name: str) -> Optional[str]:
    try:
        return _clean(st.secrets.get(name))
    except Exception as exc:  # noqa: BLE001 — no secrets file, bad TOML, etc.
        logger.debug("Streamlit secrets unavailable (%s)", type(exc).__name__)
        return None


def get_ai_key(provider_id: str) -> Optional[ResolvedKey]:
    """Find the API key for a provider, or None if there is none.

    Raises InvalidKeyFormatError if the USER typed something that is not a
    plausible key. Malformed keys in secrets/env are ignored with a warning
    (the warning never contains the value).
    """
    cfg = provider_config(provider_id)

    # 1) User input
    typed = _clean(st.session_state.get(user_key_state_name(provider_id)))
    if typed is not None:
        if not is_valid_key_format(typed):
            raise InvalidKeyFormatError("API key has an invalid format")
        return ResolvedKey(typed, SOURCE_USER)

    # 2) Streamlit secrets, 3) environment variable
    candidates = (
        (SOURCE_SECRETS, _read_streamlit_secret(cfg["secret_name"])),
        (SOURCE_ENV, _clean(os.environ.get(cfg["env_var"]))),
    )
    for source, value in candidates:
        if value is None:
            continue
        if not is_valid_key_format(value):
            logger.warning(
                "Ignoring %s key for provider %r: invalid format", source, provider_id
            )
            continue
        return ResolvedKey(value, source)

    return None


# ----------------------------------------------------------------------------
# Quota
# ----------------------------------------------------------------------------
def quota_limit(source: str) -> Optional[int]:
    """Max AI calls per session for this key source (None = unlimited)."""
    if source in AI_QUOTA_LIMITED_SOURCES:
        return AI_MAX_CALLS_HOSTED_KEY
    return AI_MAX_CALLS_USER_KEY


def calls_used() -> int:
    used = st.session_state.get(QUOTA_STATE_KEY, 0)
    return used if isinstance(used, int) and used >= 0 else 0


def calls_left(source: str) -> Optional[int]:
    """Calls remaining this session, or None when unlimited."""
    limit = quota_limit(source)
    if limit is None:
        return None
    return max(0, limit - calls_used())


def check_quota(source: str) -> None:
    """Raise QuotaExceededError if no calls are left. Call BEFORE the API request."""
    left = calls_left(source)
    if left is not None and left <= 0:
        raise QuotaExceededError("AI quota for this session is used up")


def record_call(source: str) -> None:
    """Count one successful call. Unlimited sources are not counted."""
    if quota_limit(source) is not None:
        st.session_state[QUOTA_STATE_KEY] = calls_used() + 1
