"""Render simple product silhouettes for the demo catalog and attach them as images.

The pictures are generated here, so Wardrobe owns them ("brand_granted" is accurate for demo
data). Real catalogs get images from collectors with their own usage status.

Run with:  python -m app.seed.demo_images [--reset]   (after python -m app.seed.demo)
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models import Brand, Product, ProductImage, ProductVariant

MEDIA_DIR = Path(__file__).resolve().parents[2] / "media" / "demo"
W, H = 600, 800
OUTLINE = (200, 200, 200)
BG = (246, 245, 243)


def _hex(code: str | None) -> tuple[int, int, int]:
    code = (code or "#888888").lstrip("#")
    return tuple(int(code[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _shade(rgb, f: float):
    return tuple(max(0, min(255, int(c * f))) for c in rgb)


def _tee(d, c, long_sleeve=False, collar=False, hood=False):
    sleeve = [(150, 230), (60, 330), (110, 370), (170, 300)]
    if long_sleeve:
        sleeve = [(150, 230), (70, 560), (120, 575), (180, 320)]
    body = [(200, 190), (400, 190), (450, 230), (450, 640), (150, 640), (150, 230)]
    d.polygon(body, fill=c, outline=OUTLINE, width=3)
    d.polygon(sleeve, fill=c, outline=OUTLINE, width=3)
    d.polygon([(W - x, y) for x, y in sleeve], fill=c, outline=OUTLINE, width=3)
    if hood:
        d.ellipse((220, 110, 380, 250), fill=_shade(c, 0.9), outline=OUTLINE, width=3)
        d.rectangle((230, 470, 370, 560), outline=_shade(c, 0.8), width=4)
    elif collar:
        d.polygon([(250, 190), (300, 250), (350, 190)], fill=_shade(c, 0.85))
        for y in range(270, 620, 60):
            d.ellipse((294, y, 306, y + 12), fill=_shade(c, 0.7))
    else:
        d.arc((250, 160, 350, 230), 0, 180, fill=_shade(c, 0.75), width=6)


def _dress(d, c):
    d.polygon([(230, 150), (370, 150), (390, 360), (210, 360)], fill=c, outline=OUTLINE, width=3)
    d.polygon([(210, 360), (390, 360), (500, 720), (100, 720)], fill=c, outline=OUTLINE, width=3)
    d.line((210, 360, 390, 360), fill=_shade(c, 0.8), width=6)


def _joggers(d, c):
    d.polygon([(190, 130), (410, 130), (420, 700), (320, 700), (300, 300), (280, 700), (180, 700)],
              fill=c, outline=OUTLINE, width=3)  # fmt: skip
    d.rectangle((190, 130, 410, 170), fill=_shade(c, 0.85))
    d.rectangle((180, 670, 280, 700), fill=_shade(c, 0.8))
    d.rectangle((320, 670, 420, 700), fill=_shade(c, 0.8))


def _sneaker(d, c):
    d.polygon([(90, 520), (120, 400), (260, 380), (330, 300), (420, 300), (440, 420), (530, 470),
               (540, 540), (90, 540)], fill=c, outline=OUTLINE, width=3)  # fmt: skip
    d.rounded_rectangle((80, 530, 550, 580), radius=20, fill=(250, 250, 250), outline=OUTLINE)
    for x in range(300, 420, 30):
        d.line((x, 330, x + 20, 380), fill=_shade(c, 0.7), width=5)


def _crossbody(d, c):
    d.line((180, 140, 300, 420), fill=_shade(c, 0.8), width=10)
    d.line((420, 140, 300, 420), fill=_shade(c, 0.8), width=10)
    d.rounded_rectangle((170, 400, 430, 600), radius=30, fill=c, outline=OUTLINE, width=3)
    d.line((170, 470, 430, 470), fill=_shade(c, 0.8), width=4)


def _tote(d, c):
    d.arc((200, 160, 300, 360), 180, 360, fill=_shade(c, 0.8), width=12)
    d.arc((300, 160, 400, 360), 180, 360, fill=_shade(c, 0.8), width=12)
    d.polygon([(150, 260), (450, 260), (480, 660), (120, 660)], fill=c, outline=OUTLINE, width=3)


def _belt(d, c):
    d.rounded_rectangle((40, 360, 560, 430), radius=12, fill=c, outline=OUTLINE, width=3)
    d.rectangle((420, 340, 500, 450), outline=(190, 160, 60), width=10)
    for x in range(120, 400, 40):
        d.ellipse((x, 388, x + 14, 402), fill=_shade(c, 0.6))


def _wallet(d, c):
    d.rounded_rectangle((150, 300, 450, 500), radius=20, fill=c, outline=OUTLINE, width=3)
    d.line((150, 360, 450, 360), fill=_shade(c, 0.75), width=4)


SHAPES = {
    "t-shirts": _tee,
    "shirts": lambda d, c: _tee(d, c, long_sleeve=True, collar=True),
    "hoodies": lambda d, c: _tee(d, c, long_sleeve=True, hood=True),
    "dresses": _dress,
    "sportswear": _joggers,
    "trousers": _joggers,
    "sneakers": _sneaker,
    "crossbody": _crossbody,
    "handbags": _tote,
    "belts": _belt,
    "wallets": _wallet,
}


def render(category_slug: str, hex_code: str | None) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    SHAPES.get(category_slug, _wallet)(ImageDraw.Draw(img), _hex(hex_code))
    return img


def gallery(category_slug: str, hex_code: str | None) -> dict[str, Image.Image]:
    """Three temporary images per product: main, a close-up, and a styled backdrop."""
    main = render(category_slug, hex_code)
    detail = main.crop((W // 4, H // 4, W * 3 // 4, H * 3 // 4)).resize((W, H), Image.LANCZOS)
    rgb = _hex(hex_code)
    # Pale tint of the product colour; very light products get a warm grey instead.
    backdrop = tuple(int(0.85 * 255 + 0.15 * c) for c in rgb) if sum(rgb) < 650 else (232, 226, 216)
    styled = Image.new("RGB", (W, H), backdrop)
    d = ImageDraw.Draw(styled)
    product = main.resize((int(W * 0.8), int(H * 0.8)))
    mask = Image.eval(product.convert("L"), lambda v: 0 if abs(v - 245) < 6 else 255)
    ox, oy = W // 10, H // 10
    if box := mask.getbbox():  # soft floor shadow just under the product's outline
        left, _, right, bottom = box
        d.ellipse(
            (ox + left, oy + bottom - 8, ox + right, oy + bottom + 22), fill=_shade(backdrop, 0.85)
        )
    styled.paste(product, (ox, oy), mask)
    d.text((W - 70, H - 30), "DEMO", fill=_shade(backdrop, 0.6))
    return {"": main, "-detail": detail, "-styled": styled}


def attach(db: Session, reset: bool = False) -> int:
    """Attach a 3-image gallery to every demo product without images.

    reset=True first deletes demo product images (their embeddings cascade) so the gallery
    can be regenerated. Only touches brands whose slug starts with `demo-`.
    """
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    base = get_settings().media_url.rstrip("/")
    demo_products = (
        select(Product.id)
        .join(Brand, Brand.id == Product.brand_id)
        .where(Brand.slug.like("demo-%"))
    )
    if reset:
        db.execute(delete(ProductImage).where(ProductImage.product_id.in_(demo_products)))
        db.flush()
    products = db.scalars(
        select(Product)
        .where(Product.id.in_(demo_products), ~Product.images.any())
        .options(
            selectinload(Product.category),
            selectinload(Product.variants).selectinload(ProductVariant.color),
        )
    ).all()
    for p in products:
        color = next((v.color for v in p.variants if v.color), None)
        images = gallery(p.category.slug if p.category else "", color.hex_code if color else None)
        for order, (suffix, img) in enumerate(images.items()):
            img.save(MEDIA_DIR / f"{p.slug}{suffix}.png", optimize=True)
            db.add(
                ProductImage(
                    product_id=p.id,
                    image_url=f"{base}/demo/{p.slug}{suffix}.png",
                    image_role="main" if order == 0 else "gallery",
                    sort_order=order,
                    usage_permission_status="brand_granted",
                )
            )
    return len(products)


def main() -> None:
    import sys

    with SessionLocal() as db, db.begin():
        n = attach(db, reset="--reset" in sys.argv)
    print(
        f"Attached image galleries to {n} demo products." if n else "Demo images already attached."
    )


if __name__ == "__main__":
    main()
