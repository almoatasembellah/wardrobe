from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.v1.categories import build_tree
from app.db.session import get_db
from app.models import Brand, BrandSource, Category, Product
from app.schemas import BrandDetail, BrandOut, BrandSourceOut, Page
from app.services.catalog import PUBLIC_BRAND_STATUSES

router = APIRouter(prefix="/brands", tags=["brands"])

_active_count = (
    select(func.count(Product.id))
    .where(Product.brand_id == Brand.id, Product.status == "active", Product.deleted_at.is_(None))
    .correlate(Brand)
    .scalar_subquery()
)


def _public_brands():
    return select(Brand, _active_count.label("n")).where(
        Brand.status.in_(PUBLIC_BRAND_STATUSES), Brand.deleted_at.is_(None)
    )


def _out(brand: Brand, n: int) -> BrandOut:
    out = BrandOut.model_validate(brand)
    out.active_product_count = n or 0
    return out


@router.get("", response_model=Page[BrandOut])
def list_brands(
    q: str | None = None,
    country: str | None = Query(None, min_length=2, max_length=2),
    sort: str = Query("name", pattern="^(name|newest|products)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(48, ge=1, le=100),
    db: Session = Depends(get_db),
) -> Page[BrandOut]:
    stmt = _public_brands()
    if q:
        stmt = stmt.where(or_(Brand.name.ilike(f"%{q}%"), Brand.name_ar.ilike(f"%{q}%")))
    if country:
        stmt = stmt.where(Brand.country_of_origin == country.upper())
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = {
        "name": Brand.name.asc(),
        "newest": Brand.created_at.desc(),
        "products": _active_count.desc(),
    }[sort]
    rows = db.execute(stmt.order_by(order).offset((page - 1) * page_size).limit(page_size)).all()
    return Page(items=[_out(b, n) for b, n in rows], total=total, page=page, page_size=page_size)


@router.get("/{slug}", response_model=BrandDetail)
def get_brand(slug: str, db: Session = Depends(get_db)) -> BrandDetail:
    row = db.execute(_public_brands().where(Brand.slug == slug)).first()
    if row is None:
        raise HTTPException(404, "Brand not found")
    brand, n = row
    socials = db.scalars(
        select(BrandSource).where(
            BrandSource.brand_id == brand.id,
            BrandSource.is_official,
            BrandSource.source_type.in_(("website", "instagram")),
        )
    ).all()
    cat_ids = select(Product.category_id).where(
        Product.brand_id == brand.id, Product.status == "active"
    )
    categories = db.scalars(select(Category).where(Category.id.in_(cat_ids))).all()
    detail = BrandDetail.model_validate(brand)
    detail.active_product_count = n or 0
    detail.social_links = [BrandSourceOut.model_validate(s) for s in socials]
    detail.categories = build_tree(list(categories))
    return detail
