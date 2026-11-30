"""Fictional demo catalog for local development and integration tests.

All brands are invented and use example.com URLs — never load this into production.
Run with:  python -m app.seed.demo        (after `python -m app.seed.seed`)

Idempotent: if demo brands already exist it does nothing. price_history is append-only
(enforced by a DB trigger), so demo rows are not deleted; to start over, reset the local
database with `alembic downgrade base && alembic upgrade head`.
"""

import hashlib
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import (
    Attribute,
    AttributeOption,
    Brand,
    BrandSource,
    Category,
    Color,
    PriceHistory,
    Product,
    ProductAttributeValue,
    ProductSource,
    ProductVariant,
)

BRANDS = [
    ("demo-nile-thread", "Nile Thread", "خيط النيل", "Everyday cotton basics made in Egypt."),
    ("demo-qahira-leather", "Qahira Leather", "جلود القاهرة", "Hand-finished leather goods."),
    ("demo-delta-run", "Delta Run", "دلتا رن", "Sportswear and sneakers for the city."),
]

# brand, category, name, gender, material, confidence, color, sizes, price, original,
# availability, hours since last check (None = never checked)
PRODUCTS = [
    ("demo-nile-thread", "t-shirts", "Essential Cotton Tee", "men", "cotton", "0.95", "Black",
     ["S", "M", "L", "XL"], "450", None, "available", 2),
    ("demo-nile-thread", "t-shirts", "Essential Cotton Tee", "women", "cotton", "0.95", "White",
     ["XS", "S", "M"], "450", None, "available", 2),
    ("demo-nile-thread", "shirts", "Linen Camp Shirt", "men", "linen", "0.90", "Beige",
     ["M", "L"], "890", "1190", "available", 5),
    ("demo-nile-thread", "dresses", "Linen Midi Dress", "women", "linen", "0.90", "Off-White",
     ["S", "M"], "1450", None, "available", 30),
    ("demo-nile-thread", "hoodies", "Oversized Fleece Hoodie", "unisex", None, None, "Grey",
     ["M", "L", "XL"], "1100", None, "unknown", None),
    ("demo-qahira-leather", "crossbody", "Mini Crossbody Bag", "women", "leather", "0.98",
     "Brown", [], "1850", "2300", "available", 1),
    ("demo-qahira-leather", "belts", "Classic Leather Belt", "men", "leather", "0.98", "Black",
     ["90", "100", "110"], "650", None, "available", 1),
    ("demo-qahira-leather", "wallets", "Slim Card Holder", "unisex", "leather", "0.40", "Navy",
     [], "390", None, "unavailable", 4),
    ("demo-qahira-leather", "handbags", "Everyday Tote", "women", "faux_leather", "0.85",
     "Beige", [], "1200", None, "available", 200),
    ("demo-delta-run", "sneakers", "Pace Runner", "men", None, None, "White",
     ["41", "42", "43", "44"], "2400", "2900", "available", 3),
    ("demo-delta-run", "sneakers", "Pace Runner", "women", None, None, "Pink",
     ["37", "38", "39"], "2400", None, "available", 3),
    ("demo-delta-run", "sportswear", "Training Joggers", "unisex", "polyester", "0.80", "Black",
     ["S", "M", "L"], "750", None, "available", 6),
]  # fmt: skip


def load(db: Session) -> int:
    if db.scalar(select(Brand.id).where(Brand.slug.like("demo-%")).limit(1)):
        return 0
    now = datetime.now(timezone.utc)
    cats = {c.slug: c for c in db.scalars(select(Category))}
    colors = {c.name_en: c for c in db.scalars(select(Color))}
    material = db.scalar(select(Attribute).where(Attribute.code == "material"))
    options = {o.value_key: o for o in db.scalars(
        select(AttributeOption).where(AttributeOption.attribute_id == material.id)
    )}  # fmt: skip

    brands: dict[str, tuple[Brand, BrandSource]] = {}
    for slug, name, name_ar, desc in BRANDS:
        brand = Brand(
            slug=slug, name=name, name_ar=name_ar, description=desc, country_of_origin="EG",
            website_url=f"https://{slug}.example.com", status="active",
            verification_method="demo",
        )  # fmt: skip
        source = BrandSource(
            brand=brand, source_type="website", source_url=brand.website_url, is_official=True,
            collection_permission="manual_only", adapter="manual_import",
        )  # fmt: skip
        db.add_all([brand, source])
        brands[slug] = (brand, source)
    db.flush()

    for i, row in enumerate(PRODUCTS):
        (b_slug, cat, name, gender, mat, conf, color, sizes, price, orig, avail, hours) = row
        brand, source = brands[b_slug]
        checked = now - timedelta(hours=hours) if hours is not None else None
        product = Product(
            brand_id=brand.id, category_id=cats[cat].id, name=name, gender=gender,
            slug=f"{b_slug.removeprefix('demo-')}-{name.lower().replace(' ', '-')}-{gender}",
            description=f"{name} by {brand.name}. Demo product.", status="active",
            created_at=now - timedelta(days=i),
        )  # fmt: skip
        db.add(product)
        db.flush()
        url = f"{brand.website_url}/products/{product.slug}"
        listing = ProductSource(
            product_id=product.id, brand_id=brand.id, source_id=source.id,
            external_product_id=f"demo-{i}", product_url=url, canonical_url=url,
            source_title=name, raw_payload={"demo": True, "row": i},
            source_hash=hashlib.sha256(url.encode()).hexdigest(),
            last_seen_at=checked, last_checked_at=checked,
        )  # fmt: skip
        db.add(listing)
        db.flush()
        if mat:
            db.add(ProductAttributeValue(
                product_id=product.id, attribute_id=material.id, option_id=options[mat].id,
                raw_value=options[mat].name_en, confidence=Decimal(conf), source_id=source.id,
            ))  # fmt: skip
        for size in sizes or [None]:
            variant = ProductVariant(
                product_id=product.id, product_source_id=listing.id, size=size,
                color_id=colors[color].id, raw_color=color, price=Decimal(price),
                original_price=Decimal(orig) if orig else None, currency="EGP",
                availability=avail, last_checked_at=checked,
            )  # fmt: skip
            db.add(variant)
            db.flush()
            db.add(PriceHistory(
                product_variant_id=variant.id, product_source_id=listing.id,
                price=variant.price, original_price=variant.original_price, currency="EGP",
                availability=avail,
            ))  # fmt: skip
    return len(PRODUCTS)


def main() -> None:
    with SessionLocal() as db, db.begin():
        n = load(db)
    print(f"Loaded {n} demo products." if n else "Demo data already present — skipped.")


if __name__ == "__main__":
    main()
