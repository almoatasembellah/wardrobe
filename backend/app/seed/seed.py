"""Idempotent seed of reference dictionaries: categories, colors, attributes, materials.

Run with:  python -m app.seed.seed
Existing rows (matched by slug / name / code) are updated, never duplicated.
"""

import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import Attribute, AttributeOption, Category, Color

DATA = Path(__file__).parent / "data"


def _load(name: str) -> list[dict]:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def _norm_synonyms(values: list[str]) -> list[str]:
    return sorted({v.strip().lower() for v in values if v.strip()})


def seed_categories(db: Session) -> int:
    count = 0

    def upsert(node: dict, parent: Category | None, order: int) -> None:
        nonlocal count
        cat = db.scalar(select(Category).where(Category.slug == node["slug"]))
        if cat is None:
            cat = Category(slug=node["slug"])
            db.add(cat)
        cat.name_en, cat.name_ar = node["en"], node["ar"]
        cat.parent = parent
        cat.sort_order = order
        count += 1
        for i, child in enumerate(node.get("children", [])):
            upsert(child, cat, i)

    for i, root in enumerate(_load("categories.json")):
        upsert(root, None, i)
    return count


def seed_colors(db: Session) -> int:
    rows = _load("colors.json")
    for row in rows:
        color = db.scalar(select(Color).where(Color.name_en == row["en"]))
        if color is None:
            color = Color(name_en=row["en"])
            db.add(color)
        color.name_ar = row["ar"]
        color.hex_code = row["hex"]
        color.normalized_family = row["family"]
        color.synonyms = _norm_synonyms(row["synonyms"] + [row["en"], row["ar"]])
    return len(rows)


def seed_attributes(db: Session) -> int:
    count = 0
    for row in _load("attributes.json"):
        attr = db.scalar(select(Attribute).where(Attribute.code == row["code"]))
        if attr is None:
            attr = Attribute(code=row["code"])
            db.add(attr)
        attr.name_en, attr.name_ar = row["en"], row["ar"]
        attr.data_type = row["type"]
        attr.is_filterable = row["filterable"]
        db.flush()
        for i, opt in enumerate(row["options"]):
            option = db.scalar(
                select(AttributeOption).where(
                    AttributeOption.attribute_id == attr.id,
                    AttributeOption.value_key == opt["key"],
                )
            )
            if option is None:
                option = AttributeOption(attribute_id=attr.id, value_key=opt["key"])
                db.add(option)
            option.name_en, option.name_ar = opt["en"], opt["ar"]
            option.synonyms = _norm_synonyms(opt["synonyms"] + [opt["en"], opt["ar"]])
            option.sort_order = i
            count += 1
    return count


def main() -> None:
    with SessionLocal() as db, db.begin():
        c = seed_categories(db)
        k = seed_colors(db)
        a = seed_attributes(db)
    print(f"Seeded {c} categories, {k} colors, {a} attribute options.")


if __name__ == "__main__":
    main()
