"""Admin: payment settings, the orders inbox, manual orders and forwarding to brands."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.admin.deps import admin, apply_changes, audit, editor, viewer
from app.db.session import get_db
from app.models import Brand, Order, Product, ProductVariant, User
from app.models.orders import ORDER_STATUSES
from app.schemas import Page
from app.services import orders as order_service
from app.services import payments

router = APIRouter(tags=["admin: orders"])

OrderStatus = Literal[ORDER_STATUSES]  # type: ignore[valid-type]


# ---------- payment settings (admin only) ----------


class PaymentsPatch(BaseModel):
    checkout_enabled: bool | None = None
    card_enabled: bool | None = None
    cod_enabled: bool | None = None
    shipping_fee: Decimal | None = Field(None, ge=0, le=10000)
    paymob_base_url: str | None = Field(None, pattern=r"^https://")
    paymob_public_key: str | None = Field(None, max_length=200)
    paymob_integration_id: str | None = Field(None, pattern=r"^\d{0,12}$")
    paymob_secret_key: str | None = Field(None, max_length=400)  # "" keeps the stored one
    paymob_hmac_secret: str | None = Field(None, max_length=400)


@router.get("/payments/settings")
def get_payment_settings(db: Session = Depends(get_db), _: User = Depends(admin)) -> dict:
    return payments.public_view(db)


@router.patch("/payments/settings")
def update_payment_settings(
    body: PaymentsPatch, db: Session = Depends(get_db), user: User = Depends(admin)
) -> dict:
    before = payments.public_view(db)
    payments.update_settings(db, body.model_dump(exclude_none=True))
    db.flush()
    after = payments.public_view(db)
    # Audit what changed, never the secrets themselves.
    changes = {k: [before.get(k), after.get(k)] for k in after if before.get(k) != after.get(k)}
    if changes:
        audit(db, user, "payments.settings", "payments", None, changes)
    db.commit()
    return after


# ---------- orders ----------


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    product_id: uuid.UUID | None
    variant_id: uuid.UUID | None
    product_name: str
    size: str | None
    color: str | None
    store_url: str | None
    unit_price: Decimal
    quantity: int
    line_total: Decimal


class OrderRow(BaseModel):
    id: uuid.UUID
    number: str
    status: str
    source: str
    payment_method: str
    payment_status: str
    brand_id: uuid.UUID
    brand_name: str
    customer_name: str
    customer_phone: str
    city: str
    total: Decimal
    currency: str
    items_count: int
    created_at: datetime
    group_number: str | None = None  # One Order checkout this brand order belongs to


class OrderDetail(OrderRow):
    customer_email: str | None
    address: str
    notes: str | None
    subtotal: Decimal
    shipping_fee: Decimal
    payment_provider: str | None
    payment_reference: str | None
    forwarded_at: datetime | None
    forward_log: str | None
    items: list[ItemOut]
    whatsapp_link: str | None
    brand_channels: dict


def _row(order: Order, brand: Brand) -> dict:
    return {
        "id": order.id,
        "number": order.number,
        "status": order.status,
        "source": order.source,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "brand_id": order.brand_id,
        "brand_name": brand.name,
        "customer_name": order.customer_name,
        "customer_phone": order.customer_phone,
        "city": order.city,
        "total": order.total,
        "currency": order.currency,
        "items_count": sum(i.quantity for i in order.items),
        "created_at": order.created_at,
        "group_number": order.group.number if order.group_id else None,
    }


def _detail(db: Session, order: Order) -> OrderDetail:
    brand = db.get(Brand, order.brand_id)
    return OrderDetail(
        **_row(order, brand),
        customer_email=order.customer_email,
        address=order.address,
        notes=order.notes,
        subtotal=order.subtotal,
        shipping_fee=order.shipping_fee,
        payment_provider=order.payment_provider,
        payment_reference=order.payment_reference,
        forwarded_at=order.forwarded_at,
        forward_log=order.forward_log,
        items=[ItemOut.model_validate(i) for i in order.items],
        whatsapp_link=order_service.whatsapp_link(order, brand),
        brand_channels={
            "accepts_orders": brand.accepts_orders,
            "email": brand.order_email,
            "webhook": bool(brand.order_webhook_url),
            "whatsapp": brand.order_whatsapp,
        },
    )


def _get(db: Session, order_id: uuid.UUID) -> Order:
    order = db.scalars(
        select(Order).where(Order.id == order_id).options(selectinload(Order.items))
    ).first()
    if order is None:
        raise HTTPException(404, "Order not found")
    return order


@router.get("/orders", response_model=Page[OrderRow])
def list_orders(
    status: OrderStatus | None = None,
    brand_id: uuid.UUID | None = None,
    q: str | None = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(viewer),
):
    where = []
    if status:
        where.append(Order.status == status)
    if brand_id:
        where.append(Order.brand_id == brand_id)
    if q:
        term = q.strip()
        conds = [Order.customer_name.ilike(f"%{term}%"), Order.customer_phone.ilike(f"%{term}%")]
        digits = term.upper().removeprefix("DLB-")
        if digits.isdigit():
            conds.append(Order.seq == int(digits))
        where.append(or_(*conds))
    total = db.scalar(select(func.count()).select_from(Order).where(*where)) or 0
    rows = db.execute(
        select(Order, Brand)
        .join(Brand, Brand.id == Order.brand_id)
        .where(*where)
        .options(selectinload(Order.items))
        .order_by(Order.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return Page(items=[_row(o, b) for o, b in rows], total=total, page=page, page_size=page_size)


@router.get("/orders/summary")
def orders_summary(db: Session = Depends(get_db), _: User = Depends(viewer)) -> dict:
    counts = dict(db.execute(select(Order.status, func.count()).group_by(Order.status)).all())
    paid = db.scalar(
        select(func.coalesce(func.sum(Order.total), 0)).where(Order.payment_status == "paid")
    )
    return {"by_status": counts, "paid_total": str(paid), "checkout": payments.checkout_methods(db)}


@router.get("/orders/{order_id}", response_model=OrderDetail)
def get_order(order_id: uuid.UUID, db: Session = Depends(get_db), _: User = Depends(viewer)):
    return _detail(db, _get(db, order_id))


class ManualItem(BaseModel):
    product_id: uuid.UUID
    variant_id: uuid.UUID | None = None
    quantity: int = Field(1, ge=1, le=20)
    unit_price: Decimal | None = Field(None, ge=0)


class ManualCustomer(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(pattern=r"^\+?[0-9 ]{8,20}$")
    email: str | None = Field(None, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    city: str = Field(min_length=2, max_length=80)
    address: str = Field(min_length=3, max_length=500)


class ManualOrderIn(BaseModel):
    items: list[ManualItem] = Field(min_length=1, max_length=20)
    customer: ManualCustomer
    payment_method: Literal["manual", "cod", "paid_elsewhere", "card"] = "manual"
    payment_status: Literal["unpaid", "paid"] = "unpaid"
    shipping_fee: Decimal = Field(Decimal("0"), ge=0, le=10000)
    notes: str | None = Field(None, max_length=1000)
    forward_now: bool = False


@router.post("/orders", response_model=OrderDetail, status_code=201)
def create_manual_order(
    body: ManualOrderIn, db: Session = Depends(get_db), user: User = Depends(editor)
):
    lines = []
    for item in body.items:
        product = db.scalars(
            select(Product)
            .where(Product.id == item.product_id, Product.deleted_at.is_(None))
            .options(selectinload(Product.variants), selectinload(Product.sources))
        ).first()
        if product is None:
            raise HTTPException(422, "Unknown product")
        variant = db.get(ProductVariant, item.variant_id) if item.variant_id else None
        lines.append(order_service.Line(product, variant, item.quantity, item.unit_price))
    try:
        order = order_service.create_order(
            db,
            lines=lines,
            customer=body.customer.model_dump(),
            payment_method=body.payment_method,
            source="manual",
            shipping_fee=body.shipping_fee,
            created_by=user.id,
            notes=body.notes,
        )
    except order_service.OrderError as exc:
        raise HTTPException(422, str(exc)) from exc
    order.status = "placed"
    if body.payment_status == "paid":
        order_service.mark_paid(order, "manual")
    audit(db, user, "order.create", "order", order.id, {"number": [None, order.number]})
    if body.forward_now:
        order_service.forward_order(db, order)
    db.commit()
    return _detail(db, _get(db, order.id))


class OrderPatch(BaseModel):
    status: OrderStatus | None = None
    payment_status: Literal["unpaid", "paid", "failed", "refunded"] | None = None
    notes: str | None = Field(None, max_length=1000)


@router.patch("/orders/{order_id}", response_model=OrderDetail)
def update_order(
    order_id: uuid.UUID,
    body: OrderPatch,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    order = _get(db, order_id)
    changes = apply_changes(order, body.model_dump(exclude_unset=True))
    if changes:
        audit(db, user, "order.update", "order", order.id, changes)
        db.commit()
    return _detail(db, _get(db, order_id))


@router.post("/orders/{order_id}/forward", response_model=OrderDetail)
def forward_again(order_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(editor)):
    order = _get(db, order_id)
    if order.payment_method == "card" and order.payment_status != "paid":
        raise HTTPException(409, "This card order isn't paid yet")
    lines = order_service.forward_order(db, order)
    audit(db, user, "order.forward", "order", order.id, {"result": [None, " | ".join(lines)[:500]]})
    db.commit()
    return _detail(db, _get(db, order_id))


@router.get("/orders-products")
def search_products(
    q: str = Query(min_length=1, max_length=100),
    db: Session = Depends(get_db),
    _: User = Depends(viewer),
) -> list[dict]:
    """Product picker for manual orders."""
    rows = db.scalars(
        select(Product)
        .join(Brand, Brand.id == Product.brand_id)
        .where(
            Product.deleted_at.is_(None),
            Brand.deleted_at.is_(None),
            or_(Product.name.ilike(f"%{q}%"), Brand.name.ilike(f"%{q}%")),
        )
        .options(selectinload(Product.variants), selectinload(Product.brand))
        .order_by(Product.status != "active", Product.name)
        .limit(12)
    ).all()
    return [
        {
            "id": str(p.id),
            "name": p.name,
            "status": p.status,
            "brand": {"id": str(p.brand_id), "name": p.brand.name},
            "variants": [
                {
                    "id": str(v.id),
                    "size": v.size,
                    "color": v.raw_color,
                    "price": str(v.price) if v.price is not None else None,
                }
                for v in p.variants
            ],
        }
        for p in rows
    ]


@router.post("/brands/{brand_id}/order-webhook-secret")
def regenerate_webhook_secret(
    brand_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(admin)
) -> dict:
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise HTTPException(404, "Brand not found")
    brand.order_webhook_secret = order_service.new_webhook_secret()
    audit(db, user, "brand.webhook_secret", "brand", brand.id, None)
    db.commit()
    return {"secret": brand.order_webhook_secret}
