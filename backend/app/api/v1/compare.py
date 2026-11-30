import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models import Product, ProductAttributeValue
from app.schemas import CompareRow, Known
from app.services.catalog import CARD_LOAD, attribute_rows, public_products, to_card

router = APIRouter(prefix="/compare", tags=["compare"])

MAX_COMPARE = 4


def known(value) -> Known:
    """Empty/None → unknown. False and 0 stay known values."""
    if value is None or value == [] or value == "":
        return Known(known=False)
    return Known(known=True, value=value)


@router.get("", response_model=list[CompareRow])
def compare(
    products: str = Query(..., description="Comma-separated product IDs (2–4)"),
    db: Session = Depends(get_db),
) -> list[CompareRow]:
    try:
        ids = list(dict.fromkeys(uuid.UUID(p.strip()) for p in products.split(",") if p.strip()))
    except ValueError as exc:
        raise HTTPException(422, "Invalid product id") from exc
    if not 2 <= len(ids) <= MAX_COMPARE:
        raise HTTPException(422, f"Compare between 2 and {MAX_COMPARE} products")

    rows = (
        db.scalars(
            public_products()
            .where(Product.id.in_(ids))
            .options(
                *CARD_LOAD,
                selectinload(Product.attribute_values).selectinload(
                    ProductAttributeValue.attribute
                ),
                selectinload(Product.attribute_values).selectinload(ProductAttributeValue.option),
            )
        )
        .unique()
        .all()
    )
    by_id = {p.id: p for p in rows}

    out: list[CompareRow] = []
    for pid in ids:
        p = by_id.get(pid)
        if p is None:
            continue
        card = to_card(p)
        # Only confident attribute values appear as facts in a comparison.
        attrs: dict[str, list[str]] = {}
        for pav, verified in attribute_rows(p):
            if not verified:
                continue
            value = pav.option.name_en if pav.option else pav.value_text
            if value:
                attrs.setdefault(pav.attribute.code, []).append(value)
        materials = attrs.pop("material", None)
        out.append(
            CompareRow(
                product=card,
                brand=known(card.brand.name),
                product_type=known(p.category.name_en if p.category else None),
                price=known(card.price.amount if card.price else None),
                price_status=card.price.status if card.price else "unknown",
                materials=known(materials),
                colors=known([c.name_en for c in card.colors]),
                sizes=known(card.sizes),
                availability=known(None if card.availability == "unknown" else card.availability),
                attributes={k: known(", ".join(v)) for k, v in attrs.items()},
            )
        )
    return out
