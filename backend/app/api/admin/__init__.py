"""Admin API — /api/v1/admin/*. Every route requires a signed-in staff user with a role."""

from fastapi import APIRouter

from app.api.admin import (
    auth,
    brand_logo,
    catalog,
    fit,
    home,
    ops,
    orders,
    product_create,
    reports,
    requests,
    sources,
    updates,
)

router = APIRouter(prefix="/api/v1/admin")
router.include_router(auth.router)
router.include_router(product_create.router)
router.include_router(catalog.router)
router.include_router(ops.router)
router.include_router(sources.router)
router.include_router(requests.router)
router.include_router(orders.router)
router.include_router(updates.router)
router.include_router(fit.router)
router.include_router(brand_logo.router)
router.include_router(home.router)
router.include_router(home.order_router)
router.include_router(reports.router)
