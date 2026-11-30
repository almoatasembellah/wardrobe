"""Buying on Wardrobe: checkout info, placing an order, order status, Paymob callbacks."""

from __future__ import annotations

import re
import secrets
import threading
import time
import uuid
from collections import defaultdict, deque
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models import Brand, Order, OrderGroup, Product, ProductVariant
from app.services import orders as order_service
from app.services import payments
from app.services.catalog import public_products

router = APIRouter(tags=["orders"])

# Abuse guard per client IP (in-process; move to Redis with several API processes).
MAX_ORDERS_PER_HOUR = 10
_placed: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def _allow(ip: str) -> bool:
    now = time.monotonic()
    with _lock:
        stamps = _placed[ip]
        while stamps and now - stamps[0] > 3600:
            stamps.popleft()
        if len(stamps) >= MAX_ORDERS_PER_HOUR:
            return False
        stamps.append(now)
        return True


def _load(db: Session, slug: str) -> Product:
    product = db.scalars(
        public_products()
        .where(Product.slug == slug)
        .options(
            selectinload(Product.variants),
            selectinload(Product.sources),
            selectinload(Product.images),
        )
    ).first()
    if product is None:
        raise HTTPException(404, "Product not found")
    return product


@router.get("/checkout/{slug}")
def checkout_info(slug: str, db: Session = Depends(get_db)) -> dict:
    product = _load(db, slug)
    brand = db.get(Brand, product.brand_id)
    settings = payments.raw_settings(db)
    return {
        "orderable": order_service.orderable(db, product),
        "methods": payments.checkout_methods(db),
        "shipping_fee": settings["shipping_fee"],
        "currency": "EGP",
        "product": {
            "slug": product.slug,
            "name": product.name,
            "brand": {"name": brand.name, "name_ar": brand.name_ar, "slug": brand.slug},
            "image": next((i.image_url for i in product.images if i.image_role == "main"), None)
            or (product.images[0].image_url if product.images else None),
            "variants": [
                {
                    "id": str(v.id),
                    "size": v.size,
                    "color": v.raw_color,
                    "price": str(v.price) if v.price is not None else None,
                    "original_price": str(v.original_price)
                    if v.original_price is not None
                    else None,
                    "available": v.availability != "unavailable",
                }
                for v in product.variants
                if v.price is not None
            ],
        },
    }


class Customer(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(pattern=r"^\+?[0-9 ]{8,20}$")
    email: str | None = Field(None, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    city: str = Field(min_length=2, max_length=80)
    address: str = Field(min_length=5, max_length=500)
    notes: str | None = Field(None, max_length=1000)


class OrderIn(BaseModel):
    product_slug: str
    variant_id: uuid.UUID | None = None
    quantity: int = Field(1, ge=1, le=20)
    payment_method: Literal["card", "cod"]
    customer: Customer
    locale: Literal["ar", "en"] = "ar"
    website: str | None = None  # honeypot


@router.post("/orders", status_code=201)
def place_order(body: OrderIn, request: Request, db: Session = Depends(get_db)) -> dict:
    if body.website:
        raise HTTPException(422, "Invalid request")
    if not _allow(request.client.host if request.client else "unknown"):
        raise HTTPException(429, "Too many orders from this connection. Please try again later.")
    product = _load(db, body.product_slug)
    if not order_service.orderable(db, product):
        raise HTTPException(409, "This product can't be ordered on Wardrobe right now.")
    if body.payment_method not in payments.checkout_methods(db):
        raise HTTPException(409, "This payment method isn't available.")
    variant = None
    if body.variant_id:
        variant = db.get(ProductVariant, body.variant_id)
    elif len([v for v in product.variants if v.price is not None]) > 1:
        raise HTTPException(422, "Choose a size or colour.")
    try:
        order = order_service.create_order(
            db,
            lines=[order_service.Line(product, variant, body.quantity)],
            customer=body.customer.model_dump(),
            payment_method=body.payment_method,
            locale=body.locale,
        )
    except order_service.OrderError as exc:
        raise HTTPException(422, str(exc)) from exc

    redirect_url = None
    if body.payment_method == "card":
        try:
            redirect_url = payments.create_intention(db, order)
        except payments.PaymentError as exc:
            db.rollback()
            raise HTTPException(
                502, "Card payment is unavailable right now. Try cash on delivery."
            ) from exc
    db.commit()
    if body.payment_method == "cod":
        order_service.forward_in_background(order.id)
    return {
        "order": order.number,
        "token": order.access_token,
        "status": order.status,
        "total": str(order.total),
        "redirect_url": redirect_url,
    }


def _lookup(db: Session, number: str) -> Order | OrderGroup | None:
    """DLB-1234 = one brand order, DLG-5001 = a multi-brand checkout (One Order)."""
    for prefix, model in (("DLB-", Order), ("DLG-", OrderGroup)):
        if number.startswith(prefix):
            seq = number.removeprefix(prefix)
            if not seq.isdigit():
                return None
            return db.scalar(select(model).where(model.seq == int(seq)))
    return None


def _by_token(db: Session, number: str, token: str) -> Order | OrderGroup:
    found = _lookup(db, number)
    if found is None or not token or not secrets.compare_digest(found.access_token, token):
        raise HTTPException(404, "Order not found")
    return found


def _public(found: Order | OrderGroup, db: Session) -> dict:
    orders = found.orders if isinstance(found, OrderGroup) else [found]
    parts = []
    for o in orders:
        brand = db.get(Brand, o.brand_id)
        parts.append(
            {
                "order": o.number,
                "brand": brand.name,
                "status": o.status,
                "shipping_fee": str(o.shipping_fee),
                "total": str(o.total),
                "items": [
                    {
                        "name": i.product_name,
                        "size": i.size,
                        "quantity": i.quantity,
                        "unit_price": str(i.unit_price),
                    }
                    for i in o.items
                ],
            }
        )
    statuses = [o.status for o in orders]
    status = (
        statuses[0]
        if len(set(statuses)) == 1
        else ("placed" if "placed" in statuses else statuses[0])
    )
    return {
        "order": found.number,
        "status": status,
        "payment_method": found.payment_method,
        "payment_status": found.payment_status,
        "total": str(found.total),
        "shipping_fee": str(found.shipping_fee),
        "currency": found.currency,
        "brand": ", ".join(p["brand"] for p in parts),
        "parts": parts,
        "items": [i for p in parts for i in p["items"]],
    }


@router.get("/orders/{number}")
def order_status(number: str, token: str, db: Session = Depends(get_db)) -> dict:
    return _public(_by_token(db, number, token), db)


class CartItem(BaseModel):
    product_slug: str
    variant_id: uuid.UUID | None = None
    quantity: int = Field(1, ge=1, le=20)


class CartIn(BaseModel):
    items: list[CartItem] = Field(min_length=1, max_length=30)
    payment_method: Literal["card", "cod"]
    customer: Customer
    locale: Literal["ar", "en"] = "ar"
    website: str | None = None  # honeypot


@router.post("/orders/cart", status_code=201)
def place_cart_order(body: CartIn, request: Request, db: Session = Depends(get_db)) -> dict:
    """One Order: pay once for products from several brands; each brand ships its part."""
    if body.website:
        raise HTTPException(422, "Invalid request")
    if not _allow(request.client.host if request.client else "unknown"):
        raise HTTPException(429, "Too many orders from this connection. Please try again later.")
    if body.payment_method not in payments.checkout_methods(db):
        raise HTTPException(409, "This payment method is not available.")
    lines = []
    for item in body.items:
        product = _load(db, item.product_slug)
        if not order_service.orderable(db, product):
            raise HTTPException(409, f"{product.name} cannot be ordered on Wardrobe right now.")
        priced = [v for v in product.variants if v.price is not None]
        variant = db.get(ProductVariant, item.variant_id) if item.variant_id else None
        if variant is None and len(priced) > 1:
            raise HTTPException(422, f"Choose a size for {product.name}.")
        lines.append(order_service.Line(product, variant, item.quantity))
    try:
        group = order_service.create_group(
            db,
            lines=lines,
            customer=body.customer.model_dump(),
            payment_method=body.payment_method,
            locale=body.locale,
        )
    except order_service.OrderError as exc:
        raise HTTPException(422, str(exc)) from exc
    redirect_url = None
    if body.payment_method == "card":
        try:
            redirect_url = payments.create_intention(db, group)
        except payments.PaymentError as exc:
            db.rollback()
            raise HTTPException(502, "Card payment is unavailable. Try cash on delivery.") from exc
    db.commit()
    if body.payment_method == "cod":
        for o in group.orders:
            order_service.forward_in_background(o.id)
    return {
        "order": group.number,
        "token": group.access_token,
        "brands": len(group.orders),
        "total": str(group.total),
        "shipping_fee": str(group.shipping_fee),
        "redirect_url": redirect_url,
    }


def _find_paid_order(db: Session, merchant_ref: str | None) -> Order | OrderGroup | None:
    """special_reference was '<order number>-<first 8 characters of its access token>'."""
    # The token part may itself contain "-" (URL-safe tokens do), so split after the number.
    match = re.fullmatch(r"(DL[BG]-\d+)-(.+)", merchant_ref or "")
    if not match:
        return None
    number, token_prefix = match.groups()
    found = _lookup(db, number)
    if found is None or not token_prefix or not found.access_token.startswith(token_prefix):
        return None
    return found


def _apply_result(
    db: Session, found: Order | OrderGroup, success: bool, amount_cents, reference
) -> None:
    expected = int((found.total * 100).quantize(Decimal("1")))
    if success and str(amount_cents) == str(expected):
        if isinstance(found, OrderGroup):
            newly_paid = order_service.mark_group_paid(found, str(reference))
        else:
            newly_paid = [found] if order_service.mark_paid(found, str(reference)) else []
        db.commit()
        for o in newly_paid:
            order_service.forward_in_background(o.id)
        return
    if not success:
        if isinstance(found, OrderGroup):
            order_service.mark_group_failed(found, str(reference))
        else:
            order_service.mark_failed(found, str(reference))
    db.commit()


@router.post("/payments/paymob/webhook")
async def paymob_webhook(request: Request, db: Session = Depends(get_db)) -> dict:
    """Paymob's server-to-server 'transaction processed' callback (signed)."""
    body = await request.json()
    obj = body.get("obj") if isinstance(body, dict) else None
    if not isinstance(obj, dict):
        return {"ok": True}  # other callback types are ignored
    if not payments.verify_callback(
        obj, request.query_params.get("hmac", ""), payments.secret(db, "paymob_hmac_secret")
    ):
        raise HTTPException(401, "Bad signature")
    order_obj = obj.get("order") if isinstance(obj.get("order"), dict) else {}
    found = _find_paid_order(db, order_obj.get("merchant_order_id"))
    if found is None:
        return {"ok": True, "matched": False}
    _apply_result(
        db,
        found,
        bool(obj.get("success")) and not obj.get("pending"),
        obj.get("amount_cents"),
        obj.get("id"),
    )
    return {"ok": True, "matched": True}


class ReturnIn(BaseModel):
    order: str
    token: str
    params: dict[str, str]


@router.post("/payments/paymob/return")
def paymob_return(body: ReturnIn, db: Session = Depends(get_db)) -> dict:
    """The buyer came back from Paymob. The query string is signed, so it can confirm the
    payment too (useful locally, where Paymob can't reach the webhook)."""
    found = _by_token(db, body.order, body.token)
    params = body.params
    if params.get("hmac") and payments.verify_redirect(
        params, payments.secret(db, "paymob_hmac_secret")
    ):
        success = params.get("success") == "true" and params.get("pending") != "true"
        _apply_result(db, found, success, params.get("amount_cents"), params.get("id"))
        db.refresh(found)
    return _public(found, db)
