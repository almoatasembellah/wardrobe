"""catalog_cli: fill only empty fields, publish only complete products, audit everything."""

import uuid

import pytest
from sqlalchemy import delete, select

from app import catalog_cli
from app.db.session import SessionLocal
from app.models import (
    AuditLog,
    Brand,
    BrandSource,
    Category,
    Product,
    ProductImage,
    ProductSource,
    ProductVariant,
)
from app.seed import seed


@pytest.fixture()
def db():
    with SessionLocal() as s, s.begin():
        seed.seed_categories(s)
    with SessionLocal() as s:
        brand = Brand(name="Al-Mutasim Bellah Test Brand", slug=f"amb-test-{uuid.uuid4().hex[:6]}",
                      status="active")  # fmt: skip
        s.add(brand)
        s.flush()
        source = BrandSource(
            brand_id=brand.id, source_type="website", source_url="https://x.example"
        )
        s.add(source)
        s.flush()
        s.info["brand"], s.info["source"] = brand, source
        yield s
        ids = select(Product.id).where(Product.brand_id == brand.id)
        s.rollback()
        s.execute(delete(AuditLog).where(AuditLog.entity_id.in_(
            [str(i) for i in s.scalars(ids)])))  # fmt: skip
        s.execute(delete(Product).where(Product.brand_id == brand.id))
        s.execute(delete(BrandSource).where(BrandSource.brand_id == brand.id))
        s.execute(delete(Brand).where(Brand.id == brand.id))
        s.commit()


def _product(db, name, *, category=None, gender=None, photo=True, price=True, raw=None):
    brand = db.info["brand"]
    p = Product(brand_id=brand.id, name=name, slug=f"amb-{uuid.uuid4().hex[:10]}",
                status="review", category_id=category, gender=gender)  # fmt: skip
    db.add(p)
    db.flush()
    if photo:
        db.add(ProductImage(product_id=p.id, image_url=f"https://cdn.example/{p.slug}.jpg"))
    db.add(ProductVariant(product_id=p.id, price=500 if price else None, currency="EGP"))
    if raw is not None:
        db.add(ProductSource(product_id=p.id, brand_id=brand.id, source_id=db.info["source"].id,
                             product_url="https://x.example/p", external_product_id=p.slug,
                             raw_payload=raw))  # fmt: skip
    db.flush()
    db.refresh(p)
    return p


def test_reclassify_fills_only_empty_fields(db):
    jeans = db.scalar(select(Category.id).where(Category.slug == "jeans"))
    shorts = _product(db, "Essential Cotton Shorts", raw={"product_type": "", "tags": ["Men"]})
    kept = _product(db, "Cotton Shorts", category=jeans, gender="women", raw={"tags": ["Men"]})
    vest = _product(db, "The Contour Vest", raw={"product_type": "", "tags": ["set", "top"]})
    catalog_cli.reclassify(db, ("review",))
    db.flush()
    assert db.get(Category, shorts.category_id).slug == "shorts"
    assert shorts.gender == "men"
    assert kept.category_id == jeans and kept.gender == "women"  # never overwritten
    assert db.get(Category, vest.category_id).slug == "top"  # a lone "set" tag is ignored
    actions = db.scalars(select(AuditLog.action).where(AuditLog.entity_id == str(shorts.id)))
    assert list(actions) == ["product.reclassify"]


def test_publish_keeps_incomplete_products_in_review(db):
    top = db.scalar(select(Category.id).where(Category.slug == "t-shirts"))
    ok = _product(db, "Basic Tee", category=top)
    no_cat = _product(db, "Mystery Item")
    no_photo = _product(db, "Linen Tee", category=top, photo=False)
    r = catalog_cli.publish(db)
    assert ok.status == "active"
    kept = {p.id: gaps for p, gaps in r["kept"]}
    assert kept[no_cat.id] == ["category"] and kept[no_photo.id] == ["photo"]
    assert no_cat.status == "review" and no_photo.status == "review"
