"""The home page layout chosen in the admin (section order, featured products and brands)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import home

router = APIRouter(tags=["home"])


@router.get("/home")
def home_layout(db: Session = Depends(get_db)) -> dict:
    layout = home.get_layout(db)
    products, picked = home.featured_products(db, layout["featured_product_ids"])
    sale_items, sale_total = home.on_sale(db)
    return {
        "sections": [s["key"] for s in layout["sections"] if s["visible"]],
        "featured_products": [p.model_dump(mode="json") for p in products],
        "featured_products_picked": picked,
        "on_sale": [p.model_dump(mode="json") for p in sale_items],
        "on_sale_total": sale_total,
        "new_arrivals": [p.model_dump(mode="json") for p in home.new_arrivals(db)],
        "featured_brands": home.featured_brand_slugs(db, layout["featured_brand_ids"]),
    }
