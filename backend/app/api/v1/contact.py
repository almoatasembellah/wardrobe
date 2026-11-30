"""Public request form: brand listing requests, corrections and general messages."""

import threading
import time
from collections import defaultdict, deque
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import ContactRequest

router = APIRouter(tags=["contact"])

# Spam guard: per client IP, in-process (move to Redis with several API processes).
MAX_PER_WINDOW = 5
WINDOW_SECONDS = 60 * 60
_sent: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def _allow(ip: str) -> bool:
    now = time.monotonic()
    with _lock:
        stamps = _sent[ip]
        while stamps and now - stamps[0] > WINDOW_SECONDS:
            stamps.popleft()
        if len(stamps) >= MAX_PER_WINDOW:
            return False
        stamps.append(now)
        return True


class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    brand_name: str | None = Field(None, max_length=160)
    topic: Literal["brand_listing", "correction", "other"] = "other"
    message: str = Field(min_length=1, max_length=4000)
    locale: Literal["ar", "en"] = "ar"
    # Honeypot: a field hidden from people. Bots that fill every input set it.
    website: str | None = Field(None, max_length=200)


@router.post("/contact", status_code=202)
def send_request(body: ContactIn, request: Request, db: Session = Depends(get_db)) -> dict:
    if body.website:
        return {"ok": True}  # look successful to the bot, store nothing
    ip = request.client.host if request.client else "unknown"
    if not _allow(ip):
        raise HTTPException(429, "Too many requests. Please try again later.")
    db.add(
        ContactRequest(
            name=body.name.strip(),
            email=body.email.strip().lower(),
            brand_name=(body.brand_name or "").strip() or None,
            topic=body.topic,
            message=body.message.strip(),
            locale=body.locale,
        )
    )
    db.commit()
    return {"ok": True}
