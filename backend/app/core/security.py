"""Password hashing (Argon2id) and signed admin session tokens (JWT, HS256)."""

import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

_hasher = PasswordHasher()
_ALGORITHM = "HS256"
SESSION_COOKIE = "dolaba_admin"
MIN_PASSWORD_LENGTH = 12


def hash_password(password: str) -> str:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


# Verifying against a dummy hash for unknown emails keeps login timing uniform, so the
# response time doesn't reveal which emails have accounts.
_DUMMY_HASH = _hasher.hash("timing-equalizer-not-a-real-password")


def verify_dummy() -> None:
    verify_password(_DUMMY_HASH, "x")


def create_session_token(user_id: uuid.UUID, session_version: int = 0) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "sv": session_version,
        "iat": now,
        "exp": now + timedelta(hours=get_settings().admin_session_hours),
        "aud": "dolaba-admin",
    }
    return jwt.encode(payload, get_settings().secret_key, algorithm=_ALGORITHM)


def decode_session_token(token: str) -> tuple[uuid.UUID, int] | None:
    """(user id, session version) from a valid token, else None."""
    try:
        payload = jwt.decode(
            token, get_settings().secret_key, algorithms=[_ALGORITHM], audience="dolaba-admin"
        )
        return uuid.UUID(payload["sub"]), int(payload.get("sv", 0))
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None
