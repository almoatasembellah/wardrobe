"""Accuracy test for search by photo. Read-only: it never changes the database.

    python -m app.vision.evaluate                 # full run, saves a JSON report
    python -m app.vision.evaluate --limit 40      # quick run
    python -m app.vision.evaluate --compare data/eval/visual/results/<old>.json

Three kinds of query, each scored by where the right product lands in the real search
(the same code as POST /api/v1/search/image, category detection and cut-off included):

- other_photo   Another photo of the same product (that photo and near-copies of it are hidden
                from the index). "Does it find the product from a different picture?"
- phone_photo   A store photo made to look like a customer's photo: cropped, tilted, on a busy
                background, colours shifted, re-compressed. The original stays indexed (like a
                screenshot or a photo of a screen).
- real          Your own photos: put them in data/eval/visual/photos/ and list them in
                data/eval/visual/cases.csv as `photo,product_slug`. These are the best test.

Scores: R@1 / R@5 / R@10 = share of queries with the right product in the top 1 / 5 / 10;
MRR = average of 1/rank (1.0 = always first); "found" = in the results at all (the cut-off
drops far matches); category = the detected category matches the product's.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import statistics
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import Category, Product, ProductImage, ProductImageEmbedding
from app.services import visual_search
from app.services.catalog import ProductFilters, public_products
from app.vision.embedder import Embedder, get_embedder
from app.vision.indexer import MEDIA_ROOT

EVAL_DIR = Path(__file__).resolve().parents[2] / "data" / "eval" / "visual"
NEAR_COPY = 0.97  # cosine similarity above which two photos count as the same picture
DEPTH = 60  # results inspected per query


@dataclass
class Case:
    kind: str
    product_id: uuid.UUID
    image: Image.Image
    hide: list[uuid.UUID] = field(default_factory=list)
    label: str = ""


def _local_bytes(img: ProductImage) -> bytes | None:
    """The file on disk only; the test never downloads from stores."""
    candidates = []
    if img.cached_path:
        candidates.append(MEDIA_ROOT / img.cached_path)
    if "/media/" in (img.image_url or ""):
        candidates.append(MEDIA_ROOT / img.image_url.split("/media/", 1)[1])
    for path in candidates:
        path = path.resolve()
        if MEDIA_ROOT in path.parents and path.exists():
            return path.read_bytes()
    return None


def phone_like(img: Image.Image, rng: random.Random) -> Image.Image:
    """Make a clean store photo look like something a customer took or screenshotted."""
    img = img.convert("RGB")
    w, h = img.size
    keep = rng.uniform(0.72, 0.92)  # crop, off-centre
    cw, ch = int(w * keep), int(h * keep)
    x, y = rng.randint(0, w - cw), rng.randint(0, h - ch)
    img = img.crop((x, y, x + cw, y + ch))
    img = img.rotate(rng.uniform(-8, 8), expand=True, fillcolor=(128, 128, 128))
    # busy background: a noisy, blurred colour field around the item
    bw, bh = int(img.width * 1.35), int(img.height * 1.25)
    noise = Image.effect_noise((bw // 8, bh // 8), 60).convert("RGB").resize((bw, bh))
    tint = Image.new("RGB", (bw, bh), tuple(rng.randint(60, 200) for _ in range(3)))
    bg = Image.blend(noise, tint, 0.6).filter(ImageFilter.GaussianBlur(3))
    bg.paste(img, (rng.randint(0, bw - img.width), rng.randint(0, bh - img.height)))
    img = ImageEnhance.Brightness(bg).enhance(rng.uniform(0.8, 1.2))
    img = ImageEnhance.Contrast(img).enhance(rng.uniform(0.85, 1.15))
    img = ImageEnhance.Color(img).enhance(rng.uniform(0.85, 1.15))
    img.thumbnail((720, 720))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=rng.randint(55, 75))
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def _cos(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def build_cases(db: Session, model: str, limit: int | None, seed: int) -> list[Case]:
    rng = random.Random(seed)
    rows = db.execute(
        select(ProductImageEmbedding, ProductImage)
        .join(ProductImage, ProductImage.id == ProductImageEmbedding.product_image_id)
        .where(ProductImageEmbedding.model == model)
        .order_by(ProductImageEmbedding.product_id, ProductImage.sort_order, ProductImage.id)
    ).all()
    # Only products shoppers can see: hidden/removed ones never appear in results by design.
    public = set(db.scalars(public_products().with_only_columns(Product.id)))
    by_product: dict[uuid.UUID, list[tuple[ProductImageEmbedding, ProductImage]]] = {}
    for emb, img in rows:
        if emb.product_id not in public:
            continue
        by_product.setdefault(emb.product_id, []).append((emb, img))

    cases: list[Case] = []
    order = list(by_product.items())
    rng.shuffle(order)  # with --limit, sample products before loading any photo
    for pid, items in order:
        if limit and len(cases) >= limit:
            break
        for emb, img in items:
            data = _local_bytes(img)
            if data is None:
                continue
            pil = Image.open(io.BytesIO(data)).convert("RGB")
            # other_photo: hide this photo and its near-copies; needs a different photo left
            hide = [
                i.id for e, i in items
                if i.id == img.id or _cos(list(e.embedding), list(emb.embedding)) >= NEAR_COPY
            ]  # fmt: skip
            if len(hide) < len(items):
                cases.append(Case("other_photo", pid, pil, hide, str(img.id)))
            cases.append(Case("phone_photo", pid, phone_like(pil, rng), [], str(img.id)))

    cases_file = EVAL_DIR / "cases.csv"
    if cases_file.exists():
        slugs = {p.slug: p.id for p in db.scalars(select(Product))}
        with cases_file.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                photo = EVAL_DIR / "photos" / row["photo"].strip()
                pid = slugs.get(row["product_slug"].strip())
                if pid and photo.exists():
                    cases.append(
                        Case("real", pid, Image.open(photo).convert("RGB"), [], photo.name)
                    )
                else:
                    print(f"skipped real case {row}: photo or product not found")

    rng.shuffle(cases)
    if limit:
        cases = cases[:limit]
    return cases


def _category_ok(db: Session, product: Product | None, slug: str | None) -> bool | None:
    if slug is None or product is None or product.category_id is None:
        return None
    cat = db.get(Category, product.category_id)
    parent = db.get(Category, cat.parent_id) if cat and cat.parent_id else None
    return slug in {cat.slug if cat else None, parent.slug if parent else None}


def run(
    limit: int | None, seed: int, use_index: bool | None, auto_category: bool = True,
    bonus: float | None = None,
) -> dict:  # fmt: skip
    embedder: Embedder = get_embedder()
    model = embedder.model_name
    results: list[dict] = []
    with SessionLocal() as db:
        cases = build_cases(db, model, limit, seed)
        print(f"{len(cases)} queries · model {model}")
        t0 = time.perf_counter()
        vectors = []
        for i in range(0, len(cases), 16):
            vectors += embedder.embed_images([c.image for c in cases[i : i + 16]])
        embed_ms = (time.perf_counter() - t0) * 1000 / max(len(cases), 1)

        if use_index is not None:  # force a ranking path for comparisons
            original = visual_search.ranked

            def forced(*a, **k):
                k["use_index"] = use_index
                return original(*a, **k)

            visual_search.ranked = forced
        for case, vec in zip(cases, vectors, strict=True):
            t = time.perf_counter()
            res = visual_search.search(
                db, embedder, vec, ProductFilters(), auto_category=auto_category,
                page_size=DEPTH, bonus=bonus,
                exclude_image_ids=case.hide, load_products=False,
            )  # fmt: skip
            ms = (time.perf_counter() - t) * 1000
            db.rollback()  # end the read transaction (also clears SET LOCAL)
            ids = [r[0] for r in res.rows]
            rank = ids.index(case.product_id) + 1 if case.product_id in ids else None
            why = None
            if rank is None:  # where it got lost
                product = db.get(Product, case.product_id)
                cat_ok = _category_ok(db, product, res.detection.slug if res.detection else None)
                why = ("detected another category" if cat_ok is False
                       else "product has no category" if res.detection and cat_ok is None
                       else "dropped by cut-off or not similar")  # fmt: skip
            results.append({
                "kind": case.kind, "image": case.label, "product": str(case.product_id),
                "rank": rank, "why_missed": why, "search_ms": round(ms, 1),
                "detected": res.detection.slug if res.detection else None,
                "category_ok": _category_ok(db, db.get(Product, case.product_id),
                                            res.detection.slug if res.detection else None),
            })  # fmt: skip
        if use_index is not None:
            visual_search.ranked = original

    return {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": model,
        "seed": seed,
        "path": {None: "auto", True: "index", False: "exact"}[use_index],
        "auto_category": auto_category,
        "category_bonus": visual_search.CATEGORY_BONUS if bonus is None else bonus,
        "embed_ms_per_image": round(embed_ms, 1),
        "summary": summarize(results),
        "queries": results,
    }


def summarize(results: list[dict]) -> dict:
    out = {}
    for kind in ["all", "other_photo", "phone_photo", "real"]:
        rs = [r for r in results if kind == "all" or r["kind"] == kind]
        if not rs:
            continue
        ranks = [r["rank"] for r in rs]
        cat = [r["category_ok"] for r in rs if r["category_ok"] is not None]
        ms = sorted(r["search_ms"] for r in rs)
        out[kind] = {
            "queries": len(rs),
            "R@1": round(sum(1 for k in ranks if k and k <= 1) / len(rs), 3),
            "R@5": round(sum(1 for k in ranks if k and k <= 5) / len(rs), 3),
            "R@10": round(sum(1 for k in ranks if k and k <= 10) / len(rs), 3),
            "MRR": round(sum(1 / k for k in ranks if k) / len(rs), 3),
            "found": round(sum(1 for k in ranks if k) / len(rs), 3),
            "category_detected": round(len(cat) / len(rs), 3),
            "category_correct": round(sum(cat) / len(cat), 3) if cat else None,
            "search_ms_p50": round(statistics.median(ms), 1),
            "search_ms_p95": round(ms[min(len(ms) - 1, int(len(ms) * 0.95))], 1),
        }
    return out


def print_table(report: dict, previous: dict | None = None) -> None:
    cols = ["queries", "R@1", "R@5", "R@10", "MRR", "found", "category_correct",
            "search_ms_p50", "search_ms_p95"]  # fmt: skip
    print(f"\n{'':12}" + "".join(f"{c:>17}" for c in cols))
    for kind, row in report["summary"].items():
        cells = []
        for c in cols:
            v = row.get(c)
            cell = "-" if v is None else str(v)
            old = (previous or {}).get("summary", {}).get(kind, {}).get(c)
            if previous and isinstance(v, (int, float)) and isinstance(old, (int, float)):
                cell += f" ({v - old:+.3g})"
            cells.append(f"{cell:>17}")
        print(f"{kind:12}" + "".join(cells))
    print(
        f"\nembedding: {report['embed_ms_per_image']} ms per photo · ranking path: {report['path']}"
    )
    misses = [q for q in report["queries"] if not q["rank"] or q["rank"] > 10]
    reasons: dict[str, int] = {}
    for q in misses:
        key = q.get("why_missed") or "ranked below 10"
        reasons[key] = reasons.get(key, 0) + 1
    if reasons:
        print("why missed: " + ", ".join(f"{k} {v}" for k, v in sorted(reasons.items())))
    if misses:
        print(f"{len(misses)} queries missed the top 10, e.g.:")
        for q in misses[:8]:
            print(
                f"  {q['kind']:12} product {q['product'][:8]} "
                f"rank={q['rank']} detected={q['detected']}"
            )


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m app.vision.evaluate")
    ap.add_argument("--limit", type=int, help="only this many queries (quick check)")
    ap.add_argument("--seed", type=int, default=7, help="same seed = same distorted photos")
    ap.add_argument("--path", choices=["auto", "exact", "index"], default="auto")
    ap.add_argument(
        "--no-auto-category",
        action="store_true",
        help="search without the automatic category filter",
    )
    ap.add_argument("--bonus", type=float, help="try another category bonus (default: current)")
    ap.add_argument("--compare", type=Path, help="an earlier report to show differences against")
    ap.add_argument("--no-save", action="store_true")
    args = ap.parse_args()

    path = {"auto": None, "exact": False, "index": True}[args.path]
    report = run(
        args.limit, args.seed, path, auto_category=not args.no_auto_category, bonus=args.bonus
    )
    previous = json.loads(args.compare.read_text(encoding="utf-8")) if args.compare else None
    print_table(report, previous)
    if not args.no_save:
        out = EVAL_DIR / "results"
        out.mkdir(parents=True, exist_ok=True)
        tag = report["path"] + ("" if report["auto_category"] else "-nocat")
        if args.bonus is not None:
            tag += f"-bonus{args.bonus:g}"
        name = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{tag}.json"
        (out / name).write_text(json.dumps(report, indent=1), encoding="utf-8")
        print(f"saved {out / name}")


if __name__ == "__main__":
    main()
