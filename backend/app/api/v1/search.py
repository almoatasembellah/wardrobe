from dataclasses import asdict

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.v1.products import filter_params
from app.db.session import get_db
from app.schemas import SearchResult
from app.services.catalog import ProductFilters, Sort, list_products
from app.services.query_parser import parse_query

router = APIRouter(prefix="/search", tags=["search"])


@router.get("", response_model=SearchResult)
def search(
    q: str = Query(..., min_length=1, max_length=200),
    filters: ProductFilters = Depends(filter_params),
    sort: Sort = "relevance",
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=60),
    db: Session = Depends(get_db),
) -> SearchResult:
    """Free-text search. The parsed intent is merged with explicit filters;
    explicit filters win, so a user can remove a chip the parser added."""
    parsed = parse_query(q)
    if not filters.categories and parsed.category_slug:
        filters.categories = [parsed.category_slug]
    if not filters.colors:
        filters.colors = parsed.colors
    if not filters.materials:
        filters.materials = parsed.materials
    if not filters.genders and parsed.gender:
        filters.genders = [parsed.gender]
    if filters.price_min is None:
        filters.price_min = parsed.price_min
    if filters.price_max is None:
        filters.price_max = parsed.price_max
    filters.keywords = parsed.keywords

    items, total = list_products(db, filters, sort, page, page_size)
    interpreted = {
        k: v for k, v in asdict(parsed).items() if v not in (None, [], "") and k != "raw"
    }
    return SearchResult(
        items=items, total=total, page=page, page_size=page_size, interpreted=interpreted
    )
