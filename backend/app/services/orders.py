"""Creating orders and sending them to the brand.

Prices always come from the database (never from the browser). One order = one brand.
Forwarding runs in the background and tries every channel the brand has set up:
  - email (needs DOLABA_SMTP_HOST etc.)
  - a webhook (JSON POST, signed with an HMAC-SHA256 header the brand can verify)
WhatsApp can't be sent automatically without a paid API, so the admin gets a ready
wa.me link with the order text instead.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import smtplib
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from email.message import EmailMessage
from urllib.parse import quote

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.netguard import BlockedAddress, check_url
from app.db.session import SessionLocal
from app.models import Brand, Order, OrderGroup, OrderItem, Product, ProductVariant
from app.services import payments

log = logging.getLogger(__name__)


class OrderError(ValueError):
    """A problem the buyer or staff can fix; the message is shown to them."""


@dataclass
class Line:
    product: Product
    variant: ProductVariant | None
    quantity: int
    unit_price: Decimal | None = None  # staff may override for manual orders


def orderable(db: Session, product: Product) -> bool:
    """Can this product be bought on Wardrobe right now?"""
    brand = product.brand
    return bool(
        payments.checkout_methods(db)
        and brand is not None
        and brand.accepts_orders
        and brand.status == "active"
        and product.status == "active"
        and any(v.price is not None and v.availability != "unavailable" for v in product.variants)
    )


CENT = Decimal("0.01")


def _price_of(line: Line) -> Decimal:
    if line.unit_price is not None:
        return Decimal(line.unit_price).quantize(CENT)
    variant = line.variant or next((v for v in line.product.variants if v.price is not None), None)
    if variant is None or variant.price is None:
        raise OrderError(f"{line.product.name} has no price")
    return Decimal(variant.price).quantize(CENT)


def create_order(
    db: Session,
    *,
    lines: list[Line],
    customer: dict,
    payment_method: str,
    source: str = "website",
    locale: str = "ar",
    shipping_fee: Decimal | None = None,
    created_by: uuid.UUID | None = None,
    notes: str | None = None,
) -> Order:
    if not lines:
        raise OrderError("Add at least one product")
    brands = {line.product.brand_id for line in lines}
    if len(brands) != 1:
        raise OrderError("One order can only contain products from one brand")
    for line in lines:
        if line.quantity < 1 or line.quantity > 20:
            raise OrderError("Quantity must be between 1 and 20")
        if line.variant is not None and line.variant.product_id != line.product.id:
            raise OrderError("That size/colour doesn't belong to this product")
        if (
            source == "website"
            and line.variant is not None
            and line.variant.availability == "unavailable"
        ):
            raise OrderError(f"{line.product.name} ({line.variant.size or ''}) is sold out")

    if shipping_fee is None:
        shipping_fee = (
            Decimal(payments.raw_settings(db)["shipping_fee"])
            if source == "website"
            else Decimal("0")
        )
    shipping_fee = Decimal(shipping_fee).quantize(CENT)
    order = Order(
        access_token=secrets.token_urlsafe(24),
        source=source,
        status="pending_payment" if payment_method == "card" else "placed",
        payment_method=payment_method,
        payment_status="unpaid",
        brand_id=next(iter(brands)),
        customer_name=customer["name"].strip(),
        customer_phone=customer["phone"].strip(),
        customer_email=(customer.get("email") or "").strip().lower() or None,
        city=customer["city"].strip(),
        address=customer["address"].strip(),
        notes=(notes or customer.get("notes") or "").strip() or None,
        subtotal=Decimal("0"),
        shipping_fee=shipping_fee,
        total=Decimal("0"),
        locale=locale,
        created_by=created_by,
    )
    subtotal = Decimal("0")
    for line in lines:
        price = _price_of(line)
        store = max(
            line.product.sources,
            key=lambda s: s.last_checked_at or s.first_seen_at,
            default=None,
        )
        item = OrderItem(
            product_id=line.product.id,
            variant_id=line.variant.id if line.variant else None,
            product_name=line.product.name,
            size=line.variant.size if line.variant else None,
            color=(line.variant.raw_color if line.variant else None),
            store_url=store.product_url if store else None,
            unit_price=price,
            quantity=line.quantity,
            line_total=price * line.quantity,
        )
        order.items.append(item)
        subtotal += item.line_total
    order.subtotal = subtotal
    order.total = subtotal + shipping_fee
    db.add(order)
    db.flush()
    return order


def create_group(
    db: Session,
    *,
    lines: list[Line],
    customer: dict,
    payment_method: str,
    locale: str = "ar",
) -> OrderGroup:
    """One Order: one checkout across brands. Each brand gets its own order (and ships it);
    the shopper pays once for the group. Shipping is charged per brand."""
    if not lines:
        raise OrderError("Your cart is empty")
    by_brand: dict = {}
    for line in lines:
        by_brand.setdefault(line.product.brand_id, []).append(line)
    fee = Decimal(payments.raw_settings(db)["shipping_fee"]).quantize(CENT)
    group = OrderGroup(
        access_token=secrets.token_urlsafe(24),
        payment_method=payment_method,
        customer_name=customer["name"].strip(),
        customer_phone=customer["phone"].strip(),
        customer_email=(customer.get("email") or "").strip().lower() or None,
        city=customer["city"].strip(),
        address=customer["address"].strip(),
        subtotal=Decimal("0"),
        shipping_fee=Decimal("0"),
        total=Decimal("0"),
        locale=locale,
    )
    db.add(group)
    db.flush()
    for brand_lines in by_brand.values():
        order = create_order(
            db,
            lines=brand_lines,
            customer=customer,
            payment_method=payment_method,
            locale=locale,
            shipping_fee=fee,
        )
        order.group_id = group.id
        group.subtotal += order.subtotal
        group.shipping_fee += order.shipping_fee
    group.total = group.subtotal + group.shipping_fee
    db.flush()
    db.refresh(group, ["orders"])
    return group


def mark_group_paid(group: OrderGroup, reference: str | None) -> list[Order]:
    """Returns the brand orders this call moved to paid (forward each of them once)."""
    if group.payment_status == "paid":
        return []
    group.payment_status = "paid"
    group.payment_reference = (reference or "")[:100] or group.payment_reference
    return [o for o in group.orders if mark_paid(o, reference)]


def mark_group_failed(group: OrderGroup, reference: str | None) -> None:
    if group.payment_status == "paid":
        return
    group.payment_status = "failed"
    group.payment_reference = (reference or "")[:100] or group.payment_reference
    for o in group.orders:
        mark_failed(o, reference)


def mark_paid(order: Order, reference: str | None) -> bool:
    """Returns True when this call moved the order to paid (so forward it once)."""
    if order.payment_status == "paid":
        return False
    order.payment_status = "paid"
    order.payment_reference = (reference or "")[:100] or order.payment_reference
    if order.status in ("pending_payment", "payment_failed"):
        order.status = "placed"
    return True


def mark_failed(order: Order, reference: str | None) -> None:
    if order.payment_status == "paid":
        return
    order.payment_status = "failed"
    order.payment_reference = (reference or "")[:100] or order.payment_reference
    if order.status == "pending_payment":
        order.status = "payment_failed"


# ---------- forwarding to the brand ----------

PAYMENT_LABEL = {
    "card": "Paid by card on Wardrobe",
    "cod": "Cash on delivery — collect from the customer",
    "manual": "Recorded by Wardrobe staff",
    "paid_elsewhere": "Paid outside Wardrobe",
}


def order_text(order: Order, brand: Brand) -> str:
    lines = [
        f"New order {order.number} from Wardrobe for {brand.name}",
        "",
        *[
            f"- {i.quantity} × {i.product_name}"
            + (f" (size {i.size})" if i.size else "")
            + (f" ({i.color})" if i.color else "")
            + f" — {i.unit_price} {order.currency}"
            + (f"\n  {i.store_url}" if i.store_url else "")
            for i in order.items
        ],
        "",
        f"Subtotal: {order.subtotal} {order.currency}",
        f"Shipping: {order.shipping_fee} {order.currency}",
        f"Total: {order.total} {order.currency}",
        f"Payment: {PAYMENT_LABEL.get(order.payment_method, order.payment_method)}"
        + (" (paid)" if order.payment_status == "paid" else ""),
        "",
        f"Customer: {order.customer_name}",
        f"Phone: {order.customer_phone}",
        *([f"Email: {order.customer_email}"] if order.customer_email else []),
        f"Address: {order.address}, {order.city}",
        *([f"Notes: {order.notes}"] if order.notes else []),
    ]
    return "\n".join(lines)


def order_payload(order: Order, brand: Brand) -> dict:
    return {
        "event": "order.placed",
        "order": order.number,
        "brand": brand.slug,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "payment": {"method": order.payment_method, "status": order.payment_status},
        "currency": order.currency,
        "subtotal": str(order.subtotal),
        "shipping_fee": str(order.shipping_fee),
        "total": str(order.total),
        "customer": {
            "name": order.customer_name,
            "phone": order.customer_phone,
            "email": order.customer_email,
            "city": order.city,
            "address": order.address,
            "notes": order.notes,
        },
        "items": [
            {
                "name": i.product_name,
                "size": i.size,
                "color": i.color,
                "quantity": i.quantity,
                "unit_price": str(i.unit_price),
                "store_url": i.store_url,
            }
            for i in order.items
        ],
    }


def whatsapp_link(order: Order, brand: Brand) -> str | None:
    if not brand.order_whatsapp:
        return None
    digits = "".join(ch for ch in brand.order_whatsapp if ch.isdigit())
    if digits.startswith("0"):
        digits = "2" + digits  # Egyptian local number → international
    return f"https://wa.me/{digits}?text={quote(order_text(order, brand))}"


def _send_email(to: str, subject: str, body: str) -> None:
    s = get_settings()
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.smtp_from, to, subject
    msg.set_content(body)
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as smtp:
        if s.smtp_tls:
            smtp.starttls()
        if s.smtp_user:
            smtp.login(s.smtp_user, s.smtp_password)
        smtp.send_message(msg)


def forward_order(db: Session, order: Order, http: httpx.Client | None = None) -> list[str]:
    """Send the order to the brand through every channel it has. Returns log lines."""
    brand = db.get(Brand, order.brand_id)
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y-%m-%d %H:%M UTC")
    results: list[str] = []
    sent = False

    if brand.order_email:
        if not get_settings().smtp_host:
            results.append(
                f"{stamp} email: not sent — outgoing email isn't set up (DOLABA_SMTP_HOST)."
            )
        else:
            try:
                _send_email(
                    brand.order_email,
                    f"New order {order.number} — Wardrobe",
                    order_text(order, brand),
                )
                results.append(f"{stamp} email: sent to {brand.order_email}.")
                sent = True
            except (OSError, smtplib.SMTPException) as exc:
                results.append(f"{stamp} email: failed — {exc}"[:300])

    if brand.order_webhook_url:
        body = json.dumps(order_payload(order, brand), ensure_ascii=False).encode()
        sig = hmac.new(
            (brand.order_webhook_secret or "").encode(), body, hashlib.sha256
        ).hexdigest()
        own = http is None
        blocked = None
        if own:
            try:
                check_url(brand.order_webhook_url)  # SSRF guard: public addresses only
            except BlockedAddress as exc:
                blocked = str(exc)
        if blocked:
            results.append(f"{stamp} webhook: not sent ({blocked}).")
        else:
            http = http or httpx.Client(timeout=15)  # redirects are not followed
            try:
                resp = http.post(
                    brand.order_webhook_url,
                    content=body,
                    headers={
                        "Content-Type": "application/json",
                        "X-Dolaba-Signature": f"sha256={sig}",
                    },
                )
                if resp.status_code < 300:
                    results.append(f"{stamp} webhook: delivered ({resp.status_code}).")
                    sent = True
                else:
                    results.append(f"{stamp} webhook: brand answered {resp.status_code}.")
            except httpx.HTTPError as exc:
                results.append(f"{stamp} webhook: failed — {exc}"[:300])
            finally:
                if own:
                    http.close()

    if not brand.order_email and not brand.order_webhook_url:
        results.append(
            f"{stamp} no automatic channel: add an order email or webhook on the brand, "
            "or send it by WhatsApp from this page."
        )

    if sent:
        order.forwarded_at = now
        if order.status == "placed":
            order.status = "forwarded"
    order.forward_log = "\n".join(filter(None, [order.forward_log, *results]))
    return results


def forward_in_background(order_id: uuid.UUID) -> None:
    def run() -> None:
        try:
            with SessionLocal() as db:
                order = db.get(Order, order_id)
                if order is not None:
                    forward_order(db, order)
                    db.commit()
        except Exception:  # noqa: BLE001 — logged; staff can resend from the order page
            log.exception("Forwarding order %s failed", order_id)

    threading.Thread(target=run, daemon=True, name=f"forward-{order_id}").start()


def new_webhook_secret() -> str:
    return secrets.token_hex(32)
