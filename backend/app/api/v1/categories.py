from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Category
from app.schemas import CategoryOut

router = APIRouter(prefix="/categories", tags=["categories"])


def build_tree(categories: list[Category]) -> list[CategoryOut]:
    nodes = {
        c.id: CategoryOut(id=c.id, slug=c.slug, name_en=c.name_en, name_ar=c.name_ar)
        for c in categories
    }
    roots: list[CategoryOut] = []
    for c in categories:
        parent = nodes.get(c.parent_id) if c.parent_id else None
        (parent.children if parent else roots).append(nodes[c.id])
    return roots


@router.get("", response_model=list[CategoryOut])
def category_tree(db: Session = Depends(get_db)) -> list[CategoryOut]:
    rows = db.scalars(
        select(Category).where(Category.is_active).order_by(Category.sort_order, Category.name_en)
    ).all()
    return build_tree(list(rows))
