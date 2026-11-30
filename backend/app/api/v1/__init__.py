from fastapi import APIRouter

from app.api.v1 import (
    brands,
    categories,
    compare,
    contact,
    home,
    image_search,
    orders,
    outbound,
    products,
    search,
    style,
)

router = APIRouter(prefix="/api/v1")
router.include_router(categories.router)
router.include_router(brands.router)
router.include_router(products.router)
router.include_router(search.router)
router.include_router(image_search.router)
router.include_router(compare.router)
router.include_router(outbound.router)
router.include_router(contact.router)
router.include_router(orders.router)
router.include_router(style.router)
router.include_router(home.router)
