from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models import Product, ProductAttributeValue
from app.schemas import (
    AttributeOut,
    CategoryOut,
    ColorOut,
    DiscountOut,
    Page,
    ProductCard,
    ProductDetail,
    VariantOut,
)
from app.services import orders
from app.services.catalog import (
    CARD_LOAD,
    ProductFilters,
    Sort,
    attribute_rows,
    list_products,
    main_image,
    public_products,
    to_card,
    variant_price,
)

router = APIRouter(prefix="/products", tags=["products"])


def filter_params(
    category: list[str] = Query([]),
    brand: list[str] = Query([]),
    gender: list[str] = Query([], description="men | women | kids | unisex"),
    price_min: Decimal | None = Query(None, ge=0),
    price_max: Decimal | None = Query(None, ge=0),
    color: list[str] = Query([]),
    material: list[str] = Query([]),
    size: list[str] = Query([]),
    availability: str | None = Query(None, pattern="^(available|unavailable|unknown)$"),
    discounted: bool = False,
) -> ProductFilters:
    return ProductFilters(
        categories=category,
        brands=brand,
        genders=gender,
        price_min=price_min,
        price_max=price_max,
        colors=color,
        materials=material,
        sizes=size,
        availability=availability,
        discounted=discounted,
    )


@router.get("", response_model=Page[ProductCard])
def products(
    filters: ProductFilters = Depends(filter_params),
    sort: Sort = "featured",
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=60),
    db: Session = Depends(get_db),
) -> Page[ProductCard]:
    items, total = list_products(db, filters, sort, page, page_size)
    return Page(items=items, total=total, page=page, page_size=page_size)


@router.get("/{slug}", response_model=ProductDetail)
def product_detail(slug: str, db: Session = Depends(get_db)) -> ProductDetail:
    product = db.scalars(
        public_products()
        .where(Product.slug == slug)
        .options(
            *CARD_LOAD,
            selectinload(Product.sources),
            selectinload(Product.attribute_values).selectinload(ProductAttributeValue.attribute),
            selectinload(Product.attribute_values).selectinload(ProductAttributeValue.option),
        )
    ).first()
    if product is None:
        raise HTTPException(404, "Product not found")

    card = to_card(product)
    store = max(
        product.sources,
        key=lambda s: (s.last_checked_at is not None, s.last_checked_at or s.first_seen_at),
        default=None,
    )

    def related(same_brand: bool) -> list[ProductCard]:
        if product.category_id is None:
            return []
        stmt = public_products().where(
            Product.category_id == product.category_id,
            Product.id != product.id,
            Product.status == "active",
            (Product.brand_id == product.brand_id)
            if same_brand
            else (Product.brand_id != product.brand_id),
        )
        rows = db.scalars(stmt.order_by(Product.created_at.desc()).limit(8).options(*CARD_LOAD))
        return [to_card(p) for p in rows.unique()]

    return ProductDetail(
        **card.model_dump(),
        orderable=orders.orderable(db, product),
        discount=DiscountOut(
            code=product.brand.discount_code,
            note=product.brand.discount_note,
            note_ar=product.brand.discount_note_ar,
        )
        if product.brand.discount_code
        else None,
        description=product.description,
        gender=product.gender,
        category=CategoryOut.model_validate(product.category) if product.category else None,
        images=[i.image_url for i in product.images if i.usage_permission_status != "denied"]
        or ([main_image(product)] if main_image(product) else []),
        variants=[
            VariantOut(
                id=v.id,
                sku=v.sku,
                size=v.size,
                color=ColorOut.model_validate(v.color) if v.color else None,
                raw_color=v.raw_color,
                price=variant_price(v),
                availability=v.availability,
            )
            for v in product.variants
        ],
        attributes=[
            AttributeOut(
                code=pav.attribute.code,
                name_en=pav.attribute.name_en,
                name_ar=pav.attribute.name_ar,
                value_en=pav.option.name_en if pav.option else pav.value_text,
                value_ar=pav.option.name_ar if pav.option else pav.value_text,
                verified=verified,
            )
            for pav, verified in attribute_rows(product)
        ],
        # Users leave via /api/v1/out/{id} so the click is recorded; this is for display.
        store_url=store.product_url if store else None,
        similar=related(same_brand=True),
        alternatives=related(same_brand=False),
    )
