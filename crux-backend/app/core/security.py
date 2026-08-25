"""
CRUX — Security primitives: JWT issue/verify and password hashing.

Passwords use bcrypt directly (no passlib backend shim) so the behaviour is the
same across bcrypt 4.x releases. bcrypt silently truncates at 72 bytes, so long
inputs are pre-hashed with SHA-256 before hashing — otherwise two different long
passwords sharing a 72-byte prefix would both unlock the account.
"""
import base64
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict
from uuid import UUID

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings

BCRYPT_ROUNDS = 12
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128

# Passwords people pick that no amount of hashing will save.
_COMMON_PASSWORDS = {
    "password", "password1", "password123", "12345678", "123456789",
    "qwerty123", "letmein1", "iloveyou", "admin123", "welcome1",
    "abc12345", "changeme", "passw0rd", "football", "baseball",
}


# -- PASSWORD ---------------------------------------------------
def _prehash(plain: str) -> bytes:
    """Fold arbitrary-length passwords into 44 bytes so bcrypt never truncates."""
    digest = hashlib.sha256(plain.encode("utf-8")).digest()
    return base64.b64encode(digest)


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(_prehash(plain), bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode()


def verify_password(plain: str, hashed: str | None) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(_prehash(plain), hashed.encode())
    except (ValueError, TypeError):
        return False


def validate_password_strength(password: str) -> list[str]:
    """Return a list of human-readable problems; empty means the password is fine."""
    problems: list[str] = []
    if len(password) < MIN_PASSWORD_LENGTH:
        problems.append(f"must be at least {MIN_PASSWORD_LENGTH} characters")
    if len(password) > MAX_PASSWORD_LENGTH:
        problems.append(f"must be at most {MAX_PASSWORD_LENGTH} characters")
    if not re.search(r"[A-Za-z]", password):
        problems.append("must contain at least one letter")
    if not re.search(r"\d", password):
        problems.append("must contain at least one number")
    if password.lower() in _COMMON_PASSWORDS:
        problems.append("is too common - pick something less guessable")
    return problems


# -- JWT --------------------------------------------------------
def _create_token(data: Dict[str, Any], expires_delta: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        **data,
        "iat": now,
        "nbf": now,
        "exp": now + expires_delta,
        "iss": settings.APP_NAME,
        "jti": secrets.token_urlsafe(16),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_access_token(user_id: UUID, role: str = "user") -> str:
    return _create_token(
        {"sub": str(user_id), "type": "access", "role": role},
        timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def create_refresh_token(user_id: UUID) -> str:
    return _create_token(
        {"sub": str(user_id), "type": "refresh"},
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )


def decode_token(token: str) -> Dict[str, Any]:
    """Decode and validate a JWT. Raises JWTError on any failure."""
    return jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        issuer=settings.APP_NAME,
        options={"require_exp": True, "require_sub": True},
    )


def get_user_id_from_token(token: str, token_type: str = "access") -> UUID:
    payload = decode_token(token)
    if payload.get("type") != token_type:
        raise JWTError("Invalid token type")
    try:
        return UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise JWTError("Malformed subject claim") from exc


# -- OPAQUE TOKENS (email verify / password reset) --------------
def generate_opaque_token() -> tuple[str, str]:
    """Return `(raw_token, sha256_hash)`. Only the hash is ever stored."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_opaque_token(raw)


def hash_opaque_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a, b)


# -- OAUTH STATE ------------------------------------------------
def create_oauth_state() -> str:
    """A signed, self-expiring CSRF state parameter for the Google OAuth flow."""
    nonce = secrets.token_urlsafe(16)
    return _create_token({"sub": nonce, "type": "oauth_state"}, timedelta(minutes=10))


def verify_oauth_state(state: str) -> bool:
    try:
        return decode_token(state).get("type") == "oauth_state"
    except JWTError:
        return False
