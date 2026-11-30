import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.admin.deps import current_user
from app.api.admin.schemas import LoginIn, UserOut
from app.core.config import get_settings
from app.core.security import (
    SESSION_COOKIE,
    create_session_token,
    decode_session_token,
    verify_dummy,
    verify_password,
)
from app.db.session import get_db
from app.models import User

router = APIRouter(prefix="/auth", tags=["admin: auth"])

# Brute-force guard: max failed logins per (email, client IP) per window. In-process only;
# move to Redis when the API runs as several processes.
MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60
_failures: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def _too_many(key: tuple[str, str]) -> bool:
    now = time.monotonic()
    with _lock:
        attempts = _failures[key]
        while attempts and now - attempts[0] > WINDOW_SECONDS:
            attempts.popleft()
        return len(attempts) >= MAX_FAILURES


def _record_failure(key: tuple[str, str]) -> None:
    with _lock:
        _failures[key].append(time.monotonic())


@router.post("/login", response_model=UserOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    email = body.email.lower()
    key = (email, request.client.host if request.client else "unknown")
    if _too_many(key):
        raise HTTPException(429, "Too many failed attempts. Try again in 15 minutes.")

    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        verify_dummy()  # same work as a real check, so timing doesn't reveal unknown emails
        ok = False
    else:
        ok = verify_password(user.password_hash, body.password) and user.is_active
    if not ok:
        _record_failure(key)
        raise HTTPException(401, "Wrong email or password")

    with _lock:
        _failures.pop(key, None)
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(user.id, user.session_version),
        max_age=settings.admin_session_hours * 3600,
        httponly=True,  # not readable by page scripts
        samesite="strict",  # never sent on cross-site requests
        secure=settings.cookie_secure,
        path="/",
    )
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> None:
    """Ends this user's sessions on every device (the token itself can't be recalled)."""
    token = request.cookies.get(SESSION_COOKIE)
    decoded = decode_session_token(token) if token else None
    user = db.get(User, decoded[0]) if decoded else None
    if user is not None and decoded[1] == user.session_version:
        user.session_version += 1
        db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)) -> User:
    return user
