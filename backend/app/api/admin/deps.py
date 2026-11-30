"""Auth, roles, CSRF and audit helpers shared by every admin endpoint."""

from __future__ import annotations

import re
import unicodedata
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.security import SESSION_COOKIE, decode_session_token
from app.db.session import get_db
from app.models import AuditLog, User

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
CSRF_HEADER = "x-dolaba-admin"


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    decoded = decode_session_token(token) if token else None
    user = db.get(User, decoded[0]) if decoded else None
    # A token from before a logout / password or role change carries an old version.
    if user is None or not user.is_active or decoded[1] != user.session_version:
        raise HTTPException(401, "Not signed in")
    # CSRF: the cookie is SameSite=Strict, and every state-changing request must also carry
    # a custom header — which a cross-site form or image tag cannot send.
    if request.method not in SAFE_METHODS and request.headers.get(CSRF_HEADER) != "1":
        raise HTTPException(403, "Missing admin request header")
    return user


def require_role(*roles: str):
    def dependency(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "Your role does not allow this action")
        return user

    return dependency


viewer = require_role("admin", "editor", "viewer")
editor = require_role("admin", "editor")
admin = require_role("admin")


def _jsonable(value: Any) -> Any:
    if isinstance(value, uuid.UUID | Decimal | datetime | date):
        return str(value)
    return value


def apply_changes(obj: Any, data: dict[str, Any]) -> dict[str, list[Any]]:
    """Set attributes that actually change and return {field: [old, new]} for the audit log."""
    changes: dict[str, list[Any]] = {}
    for field, new in data.items():
        old = getattr(obj, field)
        if old != new:
            setattr(obj, field, new)
            changes[field] = [_jsonable(old), _jsonable(new)]
    return changes


def audit(
    db: Session,
    user: User,
    action: str,
    entity_type: str,
    entity_id: Any = None,
    changes: dict | None = None,
) -> None:
    db.add(
        AuditLog(
            user_id=user.id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            changes=changes or None,
        )
    )


def slugify(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    # Arabic-only names produce an empty ASCII slug — fall back to a short random one.
    return slug or f"item-{uuid.uuid4().hex[:8]}"
