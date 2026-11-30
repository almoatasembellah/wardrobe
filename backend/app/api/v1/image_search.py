from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from sqlalchemy.orm import Session

from app.api.v1.products import filter_params
from app.core.config import get_settings
from app.core.ratelimit import Concurrency, RateLimiter
from app.db.session import get_db
from app.schemas import ImageSearchResult
from app.services import visual_search
from app.services.catalog import ProductFilters, to_card
from app.vision.embedder import Embedder, VisionUnavailable, get_embedder
from app.vision.images import InvalidImage, decode_image

router = APIRouter(prefix="/search", tags=["search"])


def vision_embedder() -> Embedder:
    try:
        return get_embedder()
    except VisionUnavailable as exc:
        raise HTTPException(503, f"Image search is not available: {exc}") from exc


# Each search runs the vision model (~1 s of CPU): per-client limit + at most 2 at once.
IMAGE_SEARCH_LIMIT = RateLimiter(limit=20, window=60)
EMBED_SLOTS = Concurrency(2)


@router.post("/image", response_model=ImageSearchResult)
def search_by_image(
    request: Request,
    image: UploadFile = File(..., description="JPEG, PNG or WebP photo of the item"),
    filters: ProductFilters = Depends(filter_params),
    auto_category: bool = Query(
        True, description="Detect what the photo shows and only return that kind of item"
    ),
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=60),
    db: Session = Depends(get_db),
    embedder: Embedder = Depends(vision_embedder),
) -> ImageSearchResult:
    """Find visually similar products. All /products filters apply as query parameters —
    e.g. `?material=leather` narrows results to confidently-leather products.

    Relevance (with a model that understands text): the photo's category is detected
    zero-shot and results are limited to it (set auto_category=false to see everything),
    and matches far below the best one are dropped. The upload is never stored.
    """
    IMAGE_SEARCH_LIMIT.check(request, "Too many photo searches. Please wait a minute.")
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    data = image.file.read(max_bytes + 1)
    try:
        pil = decode_image(data, max_bytes)
    except InvalidImage as exc:
        raise HTTPException(422, str(exc)) from exc
    with EMBED_SLOTS.slot():
        [vector] = embedder.embed_images([pil])
    res = visual_search.search(
        db, embedder, vector, filters, auto_category=auto_category, page=page,
        page_size=page_size,
    )  # fmt: skip
    rows, detection = res.rows, res.detection
    return ImageSearchResult(
        items=[to_card(res.products[pid]) for pid, _ in rows if pid in res.products],
        total=res.total,
        page=page,
        page_size=page_size,
        similarity={str(pid): round(1 - float(d), 4) for pid, d in rows},
        model=embedder.model_name,
        detected=(
            {
                "slug": detection.slug,
                "name_en": detection.name_en,
                "name_ar": detection.name_ar,
                "level": detection.level,
                "confidence": detection.confidence,
            }
            if detection
            else None
        ),
    )
