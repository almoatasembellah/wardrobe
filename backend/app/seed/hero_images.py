# ruff: noqa: E501 — drawing coordinates read better on one line
"""Render the two hero pictures for the public home page: an open wardrobe ("dolab").

The same scene twice: a calm grey version (always shown) and the full-colour version that
the cursor / finger reveals. Original artwork drawn here, so Wardrobe owns it. Replace
frontend/public/hero/base.jpg and reveal.jpg with two real photos of the same framing when
you have them.

Run with:  python -m app.seed.hero_images
"""

from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from app.seed.demo_images import SHAPES, H, W

OUT = Path(__file__).resolve().parents[3] / "frontend" / "public" / "hero"
SIZE = (2400, 1500)

# The wardrobe sits on the right so the headline on the left stays calm.
X0, X1, TOP, BOTTOM = 1180, 2260, 170, 1330
RAIL_Y = 330

HANGING = [  # (shape, garment height) — all end above the shelf
    ("shirts", 500), ("dresses", 600), ("hoodies", 480), ("t-shirts", 420),
    ("shirts", 500), ("dresses", 580),
]  # fmt: skip

PALETTES = {
    "base": {
        "wall": ((214, 212, 208), (186, 183, 178)),
        "floor": (170, 167, 162),
        "wood": (150, 147, 142),
        "wood_dark": (122, 119, 115),
        "inside": (104, 101, 98),
        "rail": (196, 194, 190),
        "garments": ["#d9d8d5", "#bdbcb8", "#e8e7e4", "#a9a8a4", "#cfcecb", "#b4b3af"],
        "folded": ["#c9c8c4", "#b7b6b2", "#dad9d5", "#aeada9"],
        "shoes": "#d6d5d1",
        "bag": "#bfbeba",
    },
    "reveal": {
        "wall": ((241, 230, 216), (226, 205, 184)),
        "floor": (196, 160, 128),
        "wood": (153, 99, 61),
        "wood_dark": (112, 70, 42),
        "inside": (62, 42, 30),
        "rail": (222, 186, 120),
        "garments": ["#f4f1ec", "#cf8047", "#2b2a28", "#e2c3a3", "#6b7f5e", "#b15f2c"],
        "folded": ["#97501f", "#efe4d6", "#3b4a5a", "#cf8047"],
        "shoes": "#f7f5f1",
        "bag": "#b15f2c",
    },
}


def _rgb(c: str) -> tuple[int, int, int]:
    return tuple(int(c.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _vertical_gradient(size, top, bottom) -> Image.Image:
    w, h = size
    grad = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / (h - 1)
        grad.putpixel((0, y), tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return grad.resize((w, h))


def _shadow(canvas: Image.Image, box, radius: int, opacity: int) -> None:
    layer = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(layer).rounded_rectangle(box, radius=40, fill=opacity)
    layer = layer.filter(ImageFilter.GaussianBlur(radius))
    canvas.paste((20, 16, 12), (0, 0), layer)


def _garment(shape: str, colour: str, height: int) -> Image.Image:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    SHAPES[shape](ImageDraw.Draw(img), _rgb(colour))
    # Crop to the garment and scale to the wanted height.
    img = img.crop(img.getbbox())
    return img.resize((max(1, round(img.width * height / img.height)), height), Image.LANCZOS)


def _hung(shape: str, colour: str, height: int) -> Image.Image:
    """A hanging garment, seen slightly turned (narrower), so several fit on the rail."""
    g = _garment(shape, colour, height)
    return g.resize((max(1, round(g.width * 0.62)), g.height), Image.LANCZOS)


def compose(palette: dict) -> Image.Image:
    rng = random.Random(7)
    canvas = _vertical_gradient(SIZE, *palette["wall"])
    d = ImageDraw.Draw(canvas)

    # Floor and soft light from the left.
    d.rectangle((0, BOTTOM + 40, SIZE[0], SIZE[1]), fill=palette["floor"])
    light = Image.new("L", SIZE, 0)
    ImageDraw.Draw(light).ellipse((-900, -700, 1500, 1400), fill=60)
    canvas.paste((255, 255, 255), (0, 0), light.filter(ImageFilter.GaussianBlur(220)))

    # Wardrobe: shadow, body, open doors, interior.
    _shadow(canvas, (X0 - 40, BOTTOM - 10, X1 + 60, BOTTOM + 80), 40, 120)
    d.rounded_rectangle((X0 - 34, TOP - 34, X1 + 34, BOTTOM + 34), radius=18, fill=palette["wood"])
    d.rectangle((X0, TOP, X1, BOTTOM), fill=palette["inside"])
    inner = Image.new("L", SIZE, 0)
    ImageDraw.Draw(inner).rectangle(
        (X0, TOP, X1, TOP + 260), fill=70
    )  # top of the cabinet is darker
    canvas.paste((0, 0, 0), (0, 0), inner.filter(ImageFilter.GaussianBlur(60)))
    door_w = 230
    d.polygon(
        [
            (X0 - 34, TOP - 34),
            (X0 - 34 - door_w, TOP + 30),
            (X0 - 34 - door_w, BOTTOM - 30),
            (X0 - 34, BOTTOM + 34),
        ],
        fill=palette["wood_dark"],
    )
    d.polygon(
        [
            (X1 + 34, TOP - 34),
            (X1 + 34 + door_w, TOP + 30),
            (X1 + 34 + door_w, BOTTOM - 30),
            (X1 + 34, BOTTOM + 34),
        ],
        fill=palette["wood_dark"],
    )
    for dx in (X0 - 34 - door_w + 40, X1 + 34 + door_w - 52):
        d.rounded_rectangle((dx, 700, dx + 12, 860), radius=6, fill=palette["rail"])  # handles
    # Shelf.
    shelf_y = 1060
    d.rectangle((X0, shelf_y, X1, shelf_y + 22), fill=palette["wood"])

    # Rail and hanging clothes.
    d.rounded_rectangle((X0 + 20, RAIL_Y - 9, X1 - 20, RAIL_Y + 9), radius=9, fill=palette["rail"])
    slots = len(HANGING)
    span = (X1 - X0 - 240) / (slots - 1)
    for i, ((shape, height), colour) in enumerate(zip(HANGING, palette["garments"], strict=True)):
        cx = int(X0 + 120 + i * span + rng.randint(-6, 6))
        g = _hung(shape, colour, height)
        g = g.rotate(rng.uniform(-2.5, 2.5), expand=True, resample=Image.BICUBIC)
        top = RAIL_Y + 52
        # Hanger: hook + shoulders.
        d.arc((cx - 16, RAIL_Y - 22, cx + 16, RAIL_Y + 10), 180, 20, fill=palette["rail"], width=6)
        d.line((cx, RAIL_Y + 8, cx, top - 10), fill=palette["rail"], width=5)
        d.line(
            (cx - 62, top + 6, cx, top - 12, cx + 62, top + 6),
            fill=palette["rail"],
            width=7,
            joint="curve",
        )
        alpha = g.split()[3]
        shade = Image.new("RGBA", g.size, (0, 0, 0, 0))
        shade.putalpha(alpha.point(lambda a: int(a * 0.35)).filter(ImageFilter.GaussianBlur(18)))
        canvas.paste(shade, (cx - g.width // 2 + 18, top + 22), shade)
        canvas.paste(g, (cx - g.width // 2, top), g)

    # Folded stacks and shoes on the shelf, a bag on the floor.
    fx = X0 + 70
    for k, colour in enumerate(palette["folded"]):
        for j in range(3 - (k % 2)):
            y = shelf_y - 46 * (j + 1)
            d.rounded_rectangle((fx, y, fx + 190, y + 40), radius=12, fill=_rgb(colour))
            d.line(
                (fx + 14, y + 20, fx + 176, y + 20),
                fill=tuple(max(0, c - 28) for c in _rgb(colour)),
                width=3,
            )
        fx += 250
    shoe = _garment("sneakers", palette["shoes"], 150)
    for sx in (X0 + 160, X0 + 400):
        canvas.paste(shoe, (sx, BOTTOM - 150), shoe)
    bag = _garment("handbags", palette["bag"], 330)
    canvas.paste(bag, (X0 - 560, BOTTOM - 250), bag)

    # Gentle grain so it reads as a photographed set rather than flat vector art.
    noise = Image.effect_noise(SIZE, 14).convert("L").filter(ImageFilter.GaussianBlur(0.8))
    return Image.blend(canvas, Image.merge("RGB", (noise,) * 3), 0.045)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ("base", "reveal"):
        img = compose(PALETTES[name])
        img.save(OUT / f"{name}.jpg", quality=85, optimize=True, progressive=True)
        # Arabic (RTL) pages put the headline on the right, so the wardrobe moves left.
        ImageOps.mirror(img).save(
            OUT / f"{name}-rtl.jpg", quality=85, optimize=True, progressive=True
        )
    print(f"Wrote {OUT / 'base.jpg'} and {OUT / 'reveal.jpg'}")


if __name__ == "__main__":
    main()
