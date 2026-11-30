"""Requests sent from the public site's form."""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.admin.deps import apply_changes, audit, editor, viewer
from app.db.session import get_db
from app.models import ContactRequest, User
from app.schemas import Page

router = APIRouter(prefix="/requests", tags=["admin: requests"])

Status = Literal["new", "handled", "spam"]


class RequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    email: str
    brand_name: str | None
    topic: str
    message: str
    locale: str
    status: str
    created_at: datetime


class RequestPatch(BaseModel):
    status: Status


@router.get("", response_model=Page[RequestOut])
def list_requests(
    status: Status | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(viewer),
):
    where = [ContactRequest.status == status] if status else []
    total = db.scalar(select(func.count()).select_from(ContactRequest).where(*where)) or 0
    rows = db.scalars(
        select(ContactRequest)
        .where(*where)
        .order_by(ContactRequest.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return Page(items=rows, total=total, page=page, page_size=page_size)


@router.patch("/{request_id}", status_code=204)
def update_request(
    request_id: uuid.UUID,
    body: RequestPatch,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
) -> None:
    row = db.get(ContactRequest, request_id)
    if row is None:
        raise HTTPException(404, "Request not found")
    changes = apply_changes(row, {"status": body.status})
    if changes:
        audit(db, user, "request.update", "contact_request", row.id, changes)
    db.commit()
