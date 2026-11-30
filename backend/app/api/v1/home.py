"""The home page layout chosen in the admin (section order, featured products and brands)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import home, product_order, sponsorship

router = APIRouter(tags=["home"])


@router.get("/home")
def home_layout(db: Session = Depends(get_db)) -> dict:
    layout = home.get_layout(db)
    products, picked = home.featured_products(db, layout["featured_product_ids"])
    sale_items, sale_total = home.on_sale(db)
    arrivals = home.new_arrivals(db)
    brand_slugs = home.featured_brand_slugs(db, layout["featured_brand_ids"])
    # Paid placements are labelled only where staff curated them (see services/sponsorship).
    sponsors = sponsorship.sponsor_ids(db)
    if sponsors:
        if picked:
            sponsorship.label(products, layout["featured_product_ids"], sponsors)
        sponsorship.label(sale_items, product_order.get_pins(db, product_order.ON_SALE), sponsors)
        sponsorship.label(
            arrivals, product_order.get_pins(db, product_order.NEW_ARRIVALS), sponsors
        )
    sponsored_brands = home.sponsored_brand_slugs(db, brand_slugs, sponsors)
    return {
        "sections": [s["key"] for s in layout["sections"] if s["visible"]],
        "featured_products": [p.model_dump(mode="json") for p in products],
        "featured_products_picked": picked,
        "on_sale": [p.model_dump(mode="json") for p in sale_items],
        "on_sale_total": sale_total,
        "new_arrivals": [p.model_dump(mode="json") for p in arrivals],
        "featured_brands": brand_slugs,
        "sponsored_brands": sponsored_brands,
    }
