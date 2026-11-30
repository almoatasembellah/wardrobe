"""Payment settings (Admin → Payments) and the Paymob gateway.

Paymob is Egypt's most common card / wallet gateway. This uses its Intention API:
  1. our server creates an intention with the amount and buyer → gets a client secret
  2. the buyer pays on Paymob's hosted checkout page (we never see card numbers)
  3. Paymob calls our webhook and redirects the buyer back, both signed with HMAC-SHA512
Secrets are stored encrypted (app.core.crypto) and are never sent back to the browser.
"""

from __future__ import annotations

import hashlib
import hmac
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.crypto import decrypt, encrypt
from app.models import AppSetting

KEY = "payments"
SECRET_FIELDS = ("paymob_secret_key", "paymob_hmac_secret")
DEFAULTS: dict[str, Any] = {
    "checkout_enabled": False,  # show "Buy on Wardrobe" on the site
    "card_enabled": False,  # pay by card via Paymob
    "cod_enabled": True,  # cash on delivery
    "shipping_fee": "0",
    "paymob_base_url": "https://accept.paymob.com",
    "paymob_public_key": "",
    "paymob_integration_id": "",
    "paymob_secret_key": "",  # encrypted
    "paymob_hmac_secret": "",  # encrypted
}

# Field order Paymob signs (transaction processed callback / redirection).
HMAC_FIELDS = (
    "amount_cents", "created_at", "currency", "error_occured", "has_parent_transaction", "id",
    "integration_id", "is_3d_secure", "is_auth", "is_capture", "is_refunded",
    "is_standalone_payment", "is_voided", "order", "owner", "pending", "source_data.pan",
    "source_data.sub_type", "source_data.type", "success",
)  # fmt: skip


class PaymentError(Exception):
    """The gateway refused or couldn't be reached; the message is safe to show staff."""


# ---------- settings ----------


def raw_settings(db: Session) -> dict[str, Any]:
    row = db.get(AppSetting, KEY)
    return DEFAULTS | (row.value if row and isinstance(row.value, dict) else {})


def secret(db: Session, field: str) -> str:
    return decrypt(raw_settings(db).get(field))


def public_view(db: Session) -> dict[str, Any]:
    """Settings for the admin page: secrets replaced by 'is it set?' flags."""
    data = raw_settings(db)
    out = {k: v for k, v in data.items() if k not in SECRET_FIELDS}
    for field in SECRET_FIELDS:
        out[f"has_{field}"] = bool(decrypt(data.get(field)))
    out["card_ready"] = card_ready(db)
    out["webhook_url"] = webhook_url()
    out["redirect_url"] = f"{get_settings().site_url.rstrip('/')}/ar/checkout/result"
    return out


def update_settings(db: Session, changes: dict[str, Any]) -> dict[str, Any]:
    data = raw_settings(db)
    for key, value in changes.items():
        if key not in DEFAULTS or value is None:
            continue
        if key in SECRET_FIELDS:
            if value == "":
                continue  # empty = keep the stored secret
            value = encrypt(str(value))
        elif key == "shipping_fee":
            value = str(Decimal(str(value)).quantize(Decimal("0.01")))
        data[key] = value
    row = db.get(AppSetting, KEY)
    if row is None:
        db.add(AppSetting(key=KEY, value=data))
    else:
        row.value = data
    return data


def card_ready(db: Session) -> bool:
    s = raw_settings(db)
    return bool(
        s["card_enabled"]
        and s["paymob_public_key"]
        and str(s["paymob_integration_id"]).isdigit()
        and secret(db, "paymob_secret_key")
        and secret(db, "paymob_hmac_secret")
    )


def checkout_methods(db: Session) -> list[str]:
    s = raw_settings(db)
    if not s["checkout_enabled"]:
        return []
    methods = []
    if card_ready(db):
        methods.append("card")
    if s["cod_enabled"]:
        methods.append("cod")
    return methods


# ---------- Paymob ----------


def webhook_url() -> str:
    return f"{get_settings().api_public_url.rstrip('/')}/api/v1/payments/paymob/webhook"


def _cents(amount: Decimal) -> int:
    return int((amount * 100).quantize(Decimal("1")))


def create_intention(db: Session, order, client: httpx.Client | None = None) -> str:
    """Create a Paymob intention for the order and return the hosted checkout URL."""
    s = raw_settings(db)
    base = s["paymob_base_url"].rstrip("/")
    first, _, last = order.customer_name.partition(" ")
    body = {
        "amount": _cents(order.total),
        "currency": order.currency,
        "payment_methods": [int(s["paymob_integration_id"])],
        "items": [
            {
                "name": i.product_name[:50],
                "amount": _cents(i.unit_price),
                "description": (f"{i.size or ''} {i.color or ''}".strip() or i.product_name)[:255],
                "quantity": i.quantity,
            }
            for i in order.items
        ]
        + (
            [
                {
                    "name": "Shipping",
                    "amount": _cents(order.shipping_fee),
                    "description": "Shipping",
                    "quantity": 1,
                }
            ]
            if order.shipping_fee
            else []
        ),
        "billing_data": {
            "first_name": first or "NA",
            "last_name": last or "NA",
            "phone_number": order.customer_phone,
            "email": order.customer_email or "na@dolaba.example",
            "street": order.address[:200],
            "city": order.city,
            "country": "EG",
            "apartment": "NA",
            "building": "NA",
            "floor": "NA",
            "state": "NA",
        },
        "special_reference": f"{order.number}-{order.access_token[:8]}",
        "notification_url": webhook_url(),
        "redirection_url": (
            f"{get_settings().site_url.rstrip('/')}/{order.locale}/checkout/result"
            f"?order={order.number}&token={order.access_token}"
        ),
    }
    own = client is None
    client = client or httpx.Client(timeout=20)
    try:
        resp = client.post(
            f"{base}/v1/intention/",
            json=body,
            headers={"Authorization": f"Token {secret(db, 'paymob_secret_key')}"},
        )
    except httpx.HTTPError as exc:
        raise PaymentError(f"Couldn't reach Paymob: {exc}") from exc
    finally:
        if own:
            client.close()
    if resp.status_code >= 400:
        raise PaymentError(
            f"Paymob refused the payment request ({resp.status_code}): {resp.text[:200]}"
        )
    data = resp.json()
    order.payment_provider = "paymob"
    order.payment_intent_id = str(data.get("id") or "")[:100]
    return (
        f"{base}/unifiedcheckout/?publicKey={s['paymob_public_key']}"
        f"&clientSecret={data['client_secret']}"
    )


def _flatten(obj: dict, prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in obj.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(_flatten(v, key + "."))
        else:
            out[key] = v
    return out


def _value(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    return "" if v is None else str(v)


def signature(fields: dict[str, Any], hmac_secret: str) -> str:
    message = "".join(_value(fields.get(k)) for k in HMAC_FIELDS)
    return hmac.new(hmac_secret.encode(), message.encode(), hashlib.sha512).hexdigest()


def verify_callback(obj: dict, received: str, hmac_secret: str) -> bool:
    """Webhook body ('obj' of a TRANSACTION callback)."""
    flat = _flatten(obj)
    flat["order"] = (
        (obj.get("order") or {}).get("id")
        if isinstance(obj.get("order"), dict)
        else obj.get("order")
    )
    return bool(hmac_secret) and hmac.compare_digest(signature(flat, hmac_secret), received or "")


def verify_redirect(params: dict[str, str], hmac_secret: str) -> bool:
    """Query string Paymob adds when it sends the buyer back to us."""
    return bool(hmac_secret) and hmac.compare_digest(
        signature(params, hmac_secret), params.get("hmac", "")
    )
