import re
import uuid
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ratelimit import RateLimiter, client_ip
from app.db.session import get_db
from app.models import OutboundClick, Product, ProductSource
from app.services.catalog import public_products

router = APIRouter(prefix="/out", tags=["analytics"])

CLICK_LIMIT = RateLimiter(limit=60, window=60)
_UTM_KEYS = ("utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content")


def with_utm(url: str, source_page: str | None) -> str:
    """Tag the store link so the brand sees Wardrobe in its own analytics (Shopify, GA...).
    A link that already carries utm_source is left exactly as the store gave it."""
    parts = urlsplit(url)
    query = parse_qsl(parts.query, keep_blank_values=True)
    if any(k == "utm_source" for k, _ in query):
        return url
    content = re.sub(r"[^a-z0-9_-]+", "-", (source_page or "product").lower()).strip("-")[:60]
    query += [
        ("utm_source", "wardrobe"),
        ("utm_medium", "referral"),
        ("utm_campaign", "wardrobe"),
        ("utm_content", content or "product"),
    ]
    return urlunsplit(parts._replace(query=urlencode(query)))


@router.get("/{product_id}", status_code=302, response_class=RedirectResponse)
def go_to_store(
    product_id: uuid.UUID,
    request: Request,
    source_page: str | None = Query(None, max_length=200),
    sid: str | None = Query(None, max_length=64, description="Anonymous session id"),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    """Record the click, then redirect to the retailer (spec §3.8).

    The destination always comes from our database — never from the request — so this
    endpoint cannot be used as an open redirect.
    """
    product = db.scalars(public_products().where(Product.id == product_id)).first()
    if product is None:
        raise HTTPException(404, "Product not found")
    source = db.scalars(
        select(ProductSource)
        .where(ProductSource.product_id == product.id)
        .order_by(ProductSource.last_checked_at.desc().nulls_last())
        .limit(1)
    ).first()
    if source is None:
        raise HTTPException(404, "No store link for this product")

    destination = with_utm(source.product_url, source_page)
    if not CLICK_LIMIT.allow(client_ip(request)):
        # Still send the shopper on, but don't let one client inflate the click statistics.
        return RedirectResponse(destination, status_code=302)
    campaign = {k: request.query_params[k] for k in _UTM_KEYS if k in request.query_params}
    db.add(
        OutboundClick(
            product_id=product.id,
            brand_id=product.brand_id,
            product_source_id=source.id,
            anonymous_session_id=sid,
            source_page=source_page,
            referrer_page=request.headers.get("referer"),
            destination_url=destination,
            campaign=campaign or None,
        )
    )
    db.commit()
    return RedirectResponse(destination, status_code=302)
