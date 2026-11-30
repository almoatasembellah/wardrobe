import uuid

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

    if not CLICK_LIMIT.allow(client_ip(request)):
        # Still send the shopper on, but don't let one client inflate the click statistics.
        return RedirectResponse(source.product_url, status_code=302)
    campaign = {k: request.query_params[k] for k in _UTM_KEYS if k in request.query_params}
    db.add(
        OutboundClick(
            product_id=product.id,
            brand_id=product.brand_id,
            product_source_id=source.id,
            anonymous_session_id=sid,
            source_page=source_page,
            referrer_page=request.headers.get("referer"),
            destination_url=source.product_url,
            campaign=campaign or None,
        )
    )
    db.commit()
    return RedirectResponse(source.product_url, status_code=302)
