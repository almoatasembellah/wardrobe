"""Admin catalog management: brands, products, variants, images, attributes, categories."""

from __future__ import annotations

import hashlib
import io
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import exists, func, or_, select, update
from sqlalchemy.orm import Session, selectinload

from app.api.admin import schemas as s
from app.api.admin.deps import apply_changes, audit, editor, slugify, viewer
from app.core.config import get_settings
from app.db.session import get_db
from app.models import (
    Attribute,
    AttributeOption,
    Brand,
    BrandSource,
    Category,
    PriceHistory,
    Product,
    ProductAttributeValue,
    ProductImage,
    ProductImageEmbedding,
    ProductVariant,
    User,
)
from app.schemas import Page
from app.services.orders import new_webhook_secret
from app.vision import control as vision_control
from app.vision import embedder as vision_embedder
from app.vision.images import InvalidImage, decode_image
from app.vision.indexer import MEDIA_ROOT

router = APIRouter(tags=["admin: catalog"])


def _unique_slug(db: Session, model, base: str) -> str:
    slug, n = base, 2
    while db.scalar(select(model.id).where(model.slug == slug)):
        slug, n = f"{base}-{n}", n + 1
    return slug


# ======================= brands =======================

_product_count = (
    select(func.count(Product.id))
    .where(Product.brand_id == Brand.id, Product.deleted_at.is_(None))
    .correlate(Brand)
    .scalar_subquery()
)


def _brand_out(brand: Brand, count: int) -> s.BrandOut:
    out = s.BrandOut.model_validate(brand)
    out.product_count = count or 0
    return out


@router.get("/brands", response_model=Page[s.BrandOut])
def list_brands(
    q: str | None = None,
    status: str | None = None,
    country: str | None = None,
    include_deleted: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(viewer),
):
    stmt = select(Brand, _product_count.label("n"))
    if not include_deleted:
        stmt = stmt.where(Brand.deleted_at.is_(None))
    if q:
        stmt = stmt.where(or_(Brand.name.ilike(f"%{q}%"), Brand.name_ar.ilike(f"%{q}%")))
    if status:
        stmt = stmt.where(Brand.status == status)
    if country:
        stmt = stmt.where(Brand.country_of_origin == country.upper())
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(
        stmt.order_by(Brand.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return Page(
        items=[_brand_out(b, n) for b, n in rows], total=total, page=page, page_size=page_size
    )


@router.get("/brands/{brand_id}", response_model=s.BrandOut)
def get_brand(brand_id: uuid.UUID, db: Session = Depends(get_db), _: User = Depends(viewer)):
    row = db.execute(select(Brand, _product_count).where(Brand.id == brand_id)).first()
    if row is None:
        raise HTTPException(404, "Brand not found")
    return _brand_out(*row)


@router.post("/brands", response_model=s.BrandOut, status_code=201)
def create_brand(body: s.BrandIn, db: Session = Depends(get_db), user: User = Depends(editor)):
    data = body.model_dump()
    data["slug"] = _unique_slug(db, Brand, data["slug"] or slugify(body.name))
    brand = Brand(**data)
    db.add(brand)
    db.flush()
    audit(db, user, "brand.create", "brand", brand.id, {"name": [None, brand.name]})
    db.commit()
    return _brand_out(brand, 0)


@router.patch("/brands/{brand_id}", response_model=s.BrandOut)
def update_brand(
    brand_id: uuid.UUID,
    body: s.BrandPatch,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise HTTPException(404, "Brand not found")
    data = body.model_dump(exclude_unset=True)
    for key in (
        "order_email",
        "order_webhook_url",
        "order_whatsapp",
        "discount_code",
        "discount_note",
        "discount_note_ar",
    ):
        if key in data and not (data[key] or "").strip():
            data[key] = None  # an emptied field clears it
    if "discount_code" in data and data["discount_code"]:
        data["discount_code"] = data["discount_code"].strip().upper()
    sponsorship_changed = (
        data.get("sponsored_until", brand.sponsored_until) != brand.sponsored_until
    )
    if sponsorship_changed and user.role != "admin":  # paid placement is a commercial decision
        raise HTTPException(403, "Only admins can change a brand's sponsorship")
    if data.get("order_webhook_url") and not brand.order_webhook_secret:
        brand.order_webhook_secret = new_webhook_secret()  # brand verifies our requests with it
    changes = apply_changes(brand, data)
    if changes:
        audit(db, user, "brand.update", "brand", brand.id, changes)
        db.commit()
        if changes.get("status", [None, None])[1] == "active":
            vision_control.on_brand_live(db, brand.id)  # its live products become searchable
    return get_brand(brand_id, db, user)


@router.get("/brands/{brand_id}/delete-preview")
def brand_delete_preview(
    brand_id: uuid.UUID, db: Session = Depends(get_db), _: User = Depends(viewer)
) -> dict:
    """What deleting this brand takes down, shown in the confirmation dialog."""
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise HTTPException(404, "Brand not found")
    counts = dict(
        db.execute(
            select(Product.status, func.count())
            .where(Product.brand_id == brand_id, Product.deleted_at.is_(None))
            .group_by(Product.status)
        ).all()
    )
    return {
        "brand": brand.name,
        "total": sum(counts.values()),
        "active": counts.get("active", 0),
        "review": counts.get("review", 0),
        "unavailable": counts.get("unavailable", 0),
        "removed": counts.get("removed", 0),
        "sources": db.scalar(
            select(func.count())
            .select_from(BrandSource)
            .where(BrandSource.brand_id == brand_id, BrandSource.is_active)
        )
        or 0,
        "brand_is_live": brand.status == "active",
    }


@router.delete("/brands/{brand_id}")
def delete_brand(brand_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(editor)):
    """Soft delete (spec §5.1): the brand and all its products are hidden everywhere and its
    sources stop collecting. Rows and price history are kept."""
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise HTTPException(404, "Brand not found")
    now = datetime.now(timezone.utc)
    changes = apply_changes(brand, {"deleted_at": now, "status": "inactive"})
    removed = db.scalars(
        update(Product)
        .where(Product.brand_id == brand_id, Product.deleted_at.is_(None))
        .values(deleted_at=now, status="removed")
        .returning(Product.id)
    ).all()
    db.execute(update(BrandSource).where(BrandSource.brand_id == brand_id).values(is_active=False))
    changes["products_removed"] = [None, len(removed)]
    audit(db, user, "brand.delete", "brand", brand.id, changes)
    db.commit()
    return {"deleted": True, "products_removed": len(removed)}


# ======================= products =======================


def _image_url(p: Product) -> str | None:
    usable = [i for i in p.images if i.usage_permission_status != "denied"]
    mains = [i for i in usable if i.image_role == "main"]
    pick = mains or usable
    return pick[0].image_url if pick else None


@router.get("/products", response_model=Page[s.ProductRow])
def list_products(
    q: str | None = None,
    brand_id: uuid.UUID | None = None,
    status: str | None = None,
    category_id: uuid.UUID | None = None,
    missing: str | None = Query(None, pattern="^(image|material|category|price)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(viewer),
):
    material_exists = exists().where(
        ProductAttributeValue.product_id == Product.id,
        ProductAttributeValue.attribute_id == Attribute.id,
        Attribute.code == "material",
    )
    stmt = select(Product).where(Product.deleted_at.is_(None))
    if q:
        stmt = stmt.where(or_(Product.name.ilike(f"%{q}%"), Product.slug.ilike(f"%{q}%")))
    if brand_id:
        stmt = stmt.where(Product.brand_id == brand_id)
    if status:
        stmt = stmt.where(Product.status == status)
    if category_id:
        stmt = stmt.where(Product.category_id == category_id)
    if missing == "image":
        stmt = stmt.where(~Product.images.any())
    elif missing == "material":
        stmt = stmt.where(~material_exists)
    elif missing == "category":
        stmt = stmt.where(Product.category_id.is_(None))
    elif missing == "price":
        stmt = stmt.where(~Product.variants.any(ProductVariant.price.is_not(None)))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    products = db.scalars(
        stmt.order_by(Product.updated_at.desc(), Product.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .options(
            selectinload(Product.brand),
            selectinload(Product.category),
            selectinload(Product.images),
            selectinload(Product.variants),
            selectinload(Product.attribute_values).selectinload(ProductAttributeValue.attribute),
        )
    ).all()
    items = []
    for p in products:
        prices = [v.price for v in p.variants if v.price is not None]
        items.append(
            s.ProductRow(
                id=p.id,
                slug=p.slug,
                name=p.name,
                brand=s.BrandMini.model_validate(p.brand),
                category_slug=p.category.slug if p.category else None,
                status=p.status,
                gender=p.gender,
                image_url=_image_url(p),
                image_count=len(p.images),
                min_price=min(prices) if prices else None,
                currency=p.variants[0].currency if p.variants else None,
                has_material=any(a.attribute.code == "material" for a in p.attribute_values),
                updated_at=p.updated_at,
            )
        )
    return Page(items=items, total=total, page=page, page_size=page_size)


def _load_product(db: Session, product_id: uuid.UUID) -> Product:
    product = db.scalars(
        select(Product)
        .where(Product.id == product_id)
        .options(
            selectinload(Product.brand),
            selectinload(Product.images),
            selectinload(Product.sources),
            selectinload(Product.variants).selectinload(ProductVariant.color),
            selectinload(Product.attribute_values).selectinload(ProductAttributeValue.attribute),
            selectinload(Product.attribute_values).selectinload(ProductAttributeValue.option),
        )
    ).first()
    if product is None:
        raise HTTPException(404, "Product not found")
    return product


@router.get("/products/{product_id}", response_model=s.ProductDetail)
def get_product(product_id: uuid.UUID, db: Session = Depends(get_db), _: User = Depends(viewer)):
    p = _load_product(db, product_id)
    embedded = set(
        db.scalars(
            select(ProductImageEmbedding.product_image_id).where(
                ProductImageEmbedding.product_id == p.id
            )
        )
    )
    return s.ProductDetail(
        id=p.id,
        slug=p.slug,
        name=p.name,
        description=p.description,
        brand=s.BrandMini.model_validate(p.brand),
        category_id=p.category_id,
        gender=p.gender,
        status=p.status,
        created_at=p.created_at,
        updated_at=p.updated_at,
        variants=[
            s.VariantOut.model_validate(v).model_copy(
                update={"color_name": v.color.name_en if v.color else None}
            )
            for v in p.variants
        ],
        images=[
            s.ImageOut.model_validate(i).model_copy(update={"has_embedding": i.id in embedded})
            for i in sorted(p.images, key=lambda i: i.sort_order)
        ],
        attributes=[
            s.AttributeOut(
                id=a.id,
                code=a.attribute.code,
                value=a.option.name_en if a.option else a.value_text,
                confidence=a.confidence,
                verification_status=a.verification_status,
            )
            for a in p.attribute_values
        ],
        sources=[s.SourceOut.model_validate(src) for src in p.sources],
    )


@router.patch("/products/{product_id}", response_model=s.ProductDetail)
def update_product(
    product_id: uuid.UUID,
    body: s.ProductPatch,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    data = body.model_dump(exclude_unset=True)
    if data.get("category_id") and db.get(Category, data["category_id"]) is None:
        raise HTTPException(422, "Unknown category")
    changes = apply_changes(product, data)
    if changes:
        audit(db, user, "product.update", "product", product.id, changes)
        db.commit()
        if changes.get("status", [None, None])[1] == "active":
            vision_control.on_products_live(db, [product.id])
    return get_product(product_id, db, user)


@router.patch("/variants/{variant_id}", response_model=s.VariantOut)
def update_variant(
    variant_id: uuid.UUID,
    body: s.VariantPatch,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    """A staff correction counts as a fresh check: last_checked_at = now, and the new state
    is appended to price history (never overwritten)."""
    v = db.get(ProductVariant, variant_id)
    if v is None:
        raise HTTPException(404, "Variant not found")
    data = body.model_dump(exclude_unset=True, exclude={"clear_original_price"})
    if body.clear_original_price:
        data["original_price"] = None
    price = data.get("price", v.price)
    original = data.get("original_price", v.original_price)
    if original is not None and price is not None and Decimal(original) < Decimal(price):
        raise HTTPException(422, "Original price must be greater than or equal to the price")
    if body.manual_override is None:
        data.pop("manual_override", None)
        if {"price", "original_price", "availability"} & data.keys():
            data["manual_override"] = True  # a hand edit sticks until staff unlock it
    changes = apply_changes(v, data)
    v.last_checked_at = datetime.now(timezone.utc)
    db.add(
        PriceHistory(
            product_variant_id=v.id,
            product_source_id=v.product_source_id,
            price=v.price,
            original_price=v.original_price,
            currency=v.currency,
            availability=v.availability,
        )
    )
    audit(db, user, "variant.update", "variant", v.id, changes)
    db.commit()
    return s.VariantOut.model_validate(v)


@router.put("/products/{product_id}/attributes", response_model=s.ProductDetail)
def set_attribute(
    product_id: uuid.UUID,
    body: s.AttributeSet,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    """Replace a product's values for one attribute with a staff-confirmed value."""
    _load_product(db, product_id)
    attr = db.scalar(select(Attribute).where(Attribute.code == body.code))
    option = attr and db.scalar(
        select(AttributeOption).where(
            AttributeOption.attribute_id == attr.id, AttributeOption.value_key == body.option_key
        )
    )
    if option is None:
        raise HTTPException(422, "Unknown attribute or option")
    old = db.scalars(
        select(ProductAttributeValue).where(
            ProductAttributeValue.product_id == product_id,
            ProductAttributeValue.attribute_id == attr.id,
        )
    ).all()
    previous = [o.raw_value for o in old]
    for o in old:
        db.delete(o)
    db.add(
        ProductAttributeValue(
            product_id=product_id,
            attribute_id=attr.id,
            option_id=option.id,
            raw_value=option.name_en,
            confidence=Decimal("1.00"),
            verification_status="reviewed",
        )
    )
    audit(
        db, user, "attribute.set", "product", product_id, {body.code: [previous, option.value_key]}
    )
    db.commit()
    db.expire_all()
    return get_product(product_id, db, user)


@router.delete("/products/{product_id}/attributes/{attribute_value_id}", status_code=204)
def delete_attribute(
    product_id: uuid.UUID,
    attribute_value_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    pav = db.get(ProductAttributeValue, attribute_value_id)
    if pav is None or pav.product_id != product_id:
        raise HTTPException(404, "Attribute value not found")
    audit(db, user, "attribute.delete", "product", product_id, {"value": [pav.raw_value, None]})
    db.delete(pav)
    db.commit()


# ---------- images ----------

UPLOAD_DIR = MEDIA_ROOT / "uploads"


def _embed_now(db: Session, image: ProductImage, pil) -> None:
    """Embed immediately if the API already has the model loaded; otherwise the next
    re-index picks the image up."""
    model = vision_embedder._instance
    if model is None or image.usage_permission_status not in vision_control.embeddable_permissions(
        db
    ):
        return
    [vector] = model.embed_images([pil])
    db.add(
        ProductImageEmbedding(
            product_image_id=image.id,
            product_id=image.product_id,
            model=model.model_name,
            embedding=vector,
            image_hash=image.image_hash or "",
        )
    )


@router.post("/products/{product_id}/images", response_model=s.ImageOut, status_code=201)
def upload_image(
    product_id: uuid.UUID,
    image: UploadFile = File(...),
    usage_permission_status: s.ImageUsage = Form("brand_granted"),
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    """Staff upload. The uploader confirms the usage basis via usage_permission_status."""
    product = _load_product(db, product_id)
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    try:
        pil = decode_image(image.file.read(max_bytes + 1), max_bytes)
    except InvalidImage as exc:
        raise HTTPException(422, str(exc)) from exc

    folder = UPLOAD_DIR / str(product_id)
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.jpg"
    buf = io.BytesIO()
    pil.save(buf, "JPEG", quality=90)  # re-encoded: no metadata, no original bytes kept
    (folder / name).write_bytes(buf.getvalue())

    img = ProductImage(
        product_id=product_id,
        image_url=f"{get_settings().media_url.rstrip('/')}/uploads/{product_id}/{name}",
        image_hash=hashlib.sha256(buf.getvalue()).hexdigest(),
        image_role="gallery" if product.images else "main",
        sort_order=len(product.images),
        usage_permission_status=usage_permission_status,
    )
    db.add(img)
    db.flush()
    _embed_now(db, img, pil)
    audit(db, user, "image.upload", "product", product_id, {"image": [None, img.image_url]})
    db.commit()
    out = s.ImageOut.model_validate(img)
    out.has_embedding = vision_embedder._instance is not None and (
        usage_permission_status in vision_control.embeddable_permissions(db)
    )
    return out


@router.patch("/images/{image_id}", response_model=s.ImageOut)
def update_image(
    image_id: uuid.UUID,
    body: s.ImagePatch,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    img = db.get(ProductImage, image_id)
    if img is None:
        raise HTTPException(404, "Image not found")
    data = body.model_dump(exclude_unset=True)
    if data.get("image_role") == "main":
        # Only one main image per product: demote the current one.
        for other in db.scalars(
            select(ProductImage).where(
                ProductImage.product_id == img.product_id,
                ProductImage.image_role == "main",
                ProductImage.id != img.id,
            )
        ):
            other.image_role = "gallery"
    if data.get("usage_permission_status") == "denied":
        # No usage basis any more: drop its vectors too.
        db.query(ProductImageEmbedding).filter(
            ProductImageEmbedding.product_image_id == img.id
        ).delete()
    changes = apply_changes(img, data)
    audit(db, user, "image.update", "image", img.id, changes)
    db.commit()
    return s.ImageOut.model_validate(img)


@router.delete("/images/{image_id}", status_code=204)
def delete_image(image_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(editor)):
    img = db.get(ProductImage, image_id)
    if img is None:
        raise HTTPException(404, "Image not found")
    prefix = f"{get_settings().media_url.rstrip('/')}/uploads/"
    if img.image_url.startswith(prefix):
        path = (UPLOAD_DIR / img.image_url.removeprefix(prefix)).resolve()
        if UPLOAD_DIR.resolve() in path.parents:
            path.unlink(missing_ok=True)
    audit(db, user, "image.delete", "product", img.product_id, {"image": [img.image_url, None]})
    db.delete(img)  # embeddings cascade
    db.commit()


# ======================= categories =======================


@router.get("/categories", response_model=list[s.CategoryAdminOut])
def list_categories(db: Session = Depends(get_db), _: User = Depends(viewer)):
    counts = dict(
        db.execute(
            select(Product.category_id, func.count(Product.id))
            .where(Product.deleted_at.is_(None))
            .group_by(Product.category_id)
        ).all()
    )
    out = []
    for c in db.scalars(select(Category).order_by(Category.sort_order, Category.name_en)):
        row = s.CategoryAdminOut.model_validate(c)
        row.product_count = counts.get(c.id, 0)
        out.append(row)
    return out


@router.post("/categories", response_model=s.CategoryAdminOut, status_code=201)
def create_category(
    body: s.CategoryIn, db: Session = Depends(get_db), user: User = Depends(editor)
):
    if body.parent_id and db.get(Category, body.parent_id) is None:
        raise HTTPException(422, "Unknown parent category")
    cat = Category(
        name_en=body.name_en,
        name_ar=body.name_ar,
        parent_id=body.parent_id,
        slug=_unique_slug(db, Category, body.slug or slugify(body.name_en)),
    )
    db.add(cat)
    db.flush()
    audit(db, user, "category.create", "category", cat.id, {"slug": [None, cat.slug]})
    db.commit()
    return s.CategoryAdminOut.model_validate(cat)


@router.patch("/categories/{category_id}", response_model=s.CategoryAdminOut)
def update_category(
    category_id: uuid.UUID,
    body: s.CategoryPatch,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    cat = db.get(Category, category_id)
    if cat is None:
        raise HTTPException(404, "Category not found")
    changes = apply_changes(cat, body.model_dump(exclude_unset=True))
    if changes:
        audit(db, user, "category.update", "category", cat.id, changes)
        db.commit()
    return s.CategoryAdminOut.model_validate(cat)
