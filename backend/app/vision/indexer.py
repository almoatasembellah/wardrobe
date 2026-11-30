"""Embed product images that have no vector yet for the current model.

Idempotent and recoverable (spec §5.5 rule 10): re-running picks up exactly what is
missing, and a failing image is skipped and reported without stopping the batch.

Only images of products that are live on the site (active product, active brand) are
indexed. Downloaded files are kept under media/indexed/ so a rebuild doesn't download
everything again; the site keeps showing each image from its original address.

Run with:  python -m app.vision.indexer
"""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Brand, Product, ProductImage, ProductImageEmbedding
from app.services.catalog import PUBLIC_BRAND_STATUSES, PUBLIC_PRODUCT_STATUSES
from app.vision.embedder import Embedder, get_embedder
from app.vision.images import InvalidImage, decode_image

log = logging.getLogger(__name__)

MEDIA_ROOT = Path(__file__).resolve().parents[2] / "media"
# Where kept copies live (cached_path is relative to it). Tests point it at a temp folder.
KEEP_ROOT = MEDIA_ROOT
MAX_PRODUCT_IMAGE_BYTES = 15 * 1024 * 1024
BATCH_SIZE = 16
HOST_INTERVAL = 0.4  # seconds between downloads from the same image host

Fetcher = Callable[[str], bytes]
Progress = Callable[[int, int, int], None]  # (done, embedded, failed)

_last_hit: dict[str, float] = {}
_pace_lock = threading.Lock()


def _pace(url: str) -> None:
    host = urlsplit(url).netloc
    with _pace_lock:
        wait = HOST_INTERVAL - (time.monotonic() - _last_hit.get(host, 0.0))
        if wait > 0:
            time.sleep(wait)
        _last_hit[host] = time.monotonic()


def fetch_image(url: str) -> bytes:
    """Download an image; files under our own media URL are read from disk."""
    media_url = get_settings().media_url.rstrip("/") + "/"
    if url.startswith(media_url):
        path = (MEDIA_ROOT / url.removeprefix(media_url)).resolve()
        if MEDIA_ROOT not in path.parents:
            raise InvalidImage("Path escapes media root")
        return path.read_bytes()
    _pace(url)
    headers = {"User-Agent": get_settings().collector_user_agent}
    with httpx.stream("GET", url, headers=headers, timeout=20, follow_redirects=True) as resp:
        resp.raise_for_status()
        chunks, size = [], 0
        for chunk in resp.iter_bytes():
            size += len(chunk)
            if size > MAX_PRODUCT_IMAGE_BYTES:
                raise InvalidImage("Product image too large")
            chunks.append(chunk)
    return b"".join(chunks)


def _extension(data: bytes) -> str:
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    return "img"


def keep_copy(data: bytes, digest: str) -> str:
    """Save the downloaded file once (named by its hash) and return its path under media/."""
    rel = Path("indexed") / digest[:2] / f"{digest}.{_extension(data)}"
    path = KEEP_ROOT / rel
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return rel.as_posix()


@dataclass
class IndexReport:
    embedded: int = 0
    failed: list[tuple[str, str]] = field(default_factory=list)
    stopped: bool = False


def pending_images(
    db: Session,
    model: str,
    limit: int | None = None,
    *,
    permissions: Iterable[str] | None = None,
    product_ids: Iterable | None = None,
) -> list[ProductImage]:
    already = exists().where(
        ProductImageEmbedding.product_image_id == ProductImage.id,
        ProductImageEmbedding.model == model,
    )
    allowed = (
        list(permissions) if permissions is not None else get_settings().embeddable_permission_list
    )
    stmt = (
        select(ProductImage)
        .join(Product, Product.id == ProductImage.product_id)
        .join(Brand, Brand.id == Product.brand_id)
        .where(
            ~already,
            ProductImage.usage_permission_status.in_(allowed),
            Product.status.in_(PUBLIC_PRODUCT_STATUSES),
            Product.deleted_at.is_(None),
            Brand.status.in_(PUBLIC_BRAND_STATUSES),
        )
        .order_by(ProductImage.created_at)
    )
    if product_ids is not None:
        stmt = stmt.where(ProductImage.product_id.in_(list(product_ids)))
    if limit:
        stmt = stmt.limit(limit)
    return list(db.scalars(stmt))


def _read(img: ProductImage, fetch: Fetcher) -> bytes:
    """Use the kept copy when there is one; download otherwise."""
    if img.cached_path:
        root = KEEP_ROOT.resolve()
        path = (root / img.cached_path).resolve()
        if root in path.parents and path.exists():
            return path.read_bytes()
    return fetch(img.image_url)


def index_images(
    db: Session,
    embedder: Embedder,
    fetch: Fetcher = fetch_image,
    limit: int | None = None,
    *,
    permissions: Iterable[str] | None = None,
    product_ids: Iterable | None = None,
    keep_files: bool = True,
    on_progress: Progress | None = None,
    should_stop: Callable[[], bool] | None = None,
    on_start: Callable[[int], None] | None = None,
) -> IndexReport:
    report = IndexReport()
    images = pending_images(
        db, embedder.model_name, limit, permissions=permissions, product_ids=product_ids
    )
    if on_start:
        on_start(len(images))
    done = 0
    for start in range(0, len(images), BATCH_SIZE):
        if should_stop and should_stop():
            report.stopped = True
            break
        batch, decoded, hashes = images[start : start + BATCH_SIZE], [], []
        for img in batch:
            try:
                data = _read(img, fetch)
                decoded.append((img, decode_image(data, MAX_PRODUCT_IMAGE_BYTES)))
                digest = hashlib.sha256(data).hexdigest()
                hashes.append(digest)
                if keep_files and not img.cached_path:
                    img.cached_path = keep_copy(data, digest)
            except (InvalidImage, httpx.HTTPError, OSError) as exc:
                log.warning("Skipping image %s: %s", img.image_url, exc)
                report.failed.append((img.image_url, str(exc)))
        done += len(batch)
        if decoded:
            vectors = embedder.embed_images([pil for _, pil in decoded])
            for (img, _), vector, digest in zip(decoded, vectors, hashes, strict=True):
                img.image_hash = digest
                db.add(
                    ProductImageEmbedding(
                        product_image_id=img.id,
                        product_id=img.product_id,
                        model=embedder.model_name,
                        embedding=vector,
                        image_hash=digest,
                    )
                )
            report.embedded += len(decoded)
        db.commit()  # commit per batch so a crash loses at most one batch
        if on_progress:
            on_progress(done, report.embedded, len(report.failed))
    return report


def main() -> None:
    from app.db.session import SessionLocal
    from app.vision.control import embeddable_permissions

    logging.basicConfig(level=logging.INFO)
    embedder = get_embedder()
    with SessionLocal() as db:
        report = index_images(db, embedder, permissions=embeddable_permissions(db))
    print(f"Embedded {report.embedded} images with {embedder.model_name}.")
    print(f"Failed: {len(report.failed)}")
    for url, err in report.failed:
        print(f"  - {url}: {err}")


if __name__ == "__main__":
    main()
