"""Make photo search return the *kind* of item in the photo, not the whole catalogue.

Zero-shot category detection: the uploaded photo's vector is compared with text vectors
for every leaf category ("a product photo of a crossbody bag", …) from the same model.
A confident leaf match filters results to that category; otherwise, if the leaves of one
parent together are confident (e.g. several bag types), results are limited to the parent.
Nothing confident → no filter, and the similarity cutoff alone trims weak matches.
"""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass

from app.vision.embedder import Embedder, VisionUnavailable

# How each leaf category is described to the model (English works best for CLIP-style
# models). Unknown slugs fall back to the category's English name.
PROMPT_NOUNS = {
    "t-shirts": "a t-shirt",
    "shirts": "a button-up shirt",
    "trousers": "trousers",
    "jeans": "jeans",
    "dresses": "a dress",
    "jackets": "a jacket",
    "hoodies": "a hoodie",
    "sportswear": "sportswear such as joggers or leggings",
    "sneakers": "sneakers",
    "formal-shoes": "formal leather shoes",
    "boots": "boots",
    "sandals": "sandals",
    "heels": "high heel shoes",
    "handbags": "a handbag or tote bag",
    "backpacks": "a backpack",
    "crossbody": "a small crossbody bag with a strap",
    "travel-bags": "a travel bag or suitcase",
    "watches": "a wristwatch",
    "jewelry": "jewelry such as a necklace, ring or bracelet",
    "belts": "a belt",
    "wallets": "a wallet",
    "sunglasses": "sunglasses",
    "hats": "a hat or cap",
}
TEMPLATES = ("a product photo of {}", "a photo of {} on a plain background", "{}")

LEAF_MIN_CONFIDENCE = 0.45
LEAF_MARGIN = 2.0  # best leaf must be at least twice as likely as the runner-up
PARENT_MIN_CONFIDENCE = 0.60
LOGIT_SCALE = 100.0  # CLIP-style temperature for softmax over cosine similarities
# Results whose best-image similarity is this far below the top result are dropped…
SIMILARITY_WINDOW = 0.15
# …and if the ranked similarities show a clear break (a drop this big between neighbours)
# inside that window, everything after the break is dropped too.
NATURAL_GAP = 0.08


def similarity_cutoff(similarities: list[float]) -> float:
    """Lowest similarity to keep, given the best matches sorted high → low."""
    if not similarities:
        return 0.0
    top = similarities[0]
    floor = top - SIMILARITY_WINDOW
    for prev, cur in zip(similarities, similarities[1:], strict=False):
        if prev < floor:
            break
        if prev - cur >= NATURAL_GAP:
            return prev  # clear break: keep only what's above it
    return floor


@dataclass(frozen=True)
class CategoryRef:
    slug: str
    name_en: str
    name_ar: str
    parent_slug: str | None
    parent_name_en: str | None
    parent_name_ar: str | None


@dataclass(frozen=True)
class Detection:
    slug: str  # category to filter on (leaf or parent)
    name_en: str
    name_ar: str
    level: str  # "leaf" | "parent"
    confidence: float


_cache: dict[tuple[str, tuple[str, ...]], list[list[float]]] = {}
_cache_lock = threading.Lock()


def supports_text(embedder: object) -> bool:
    return callable(getattr(embedder, "embed_texts", None))


def _category_vectors(embedder: Embedder, leaves: list[CategoryRef]) -> list[list[float]]:
    key = (embedder.model_name, tuple(c.slug for c in leaves))
    with _cache_lock:
        if key in _cache:
            return _cache[key]
    prompts = [
        t.format(PROMPT_NOUNS.get(c.slug, c.name_en.lower())) for c in leaves for t in TEMPLATES
    ]
    flat = embedder.embed_texts(prompts)  # type: ignore[attr-defined]
    vectors = []
    n = len(TEMPLATES)
    for i in range(len(leaves)):
        group = flat[i * n : (i + 1) * n]
        mean = [sum(col) / n for col in zip(*group, strict=True)]
        norm = math.sqrt(sum(v * v for v in mean)) or 1.0
        vectors.append([v / norm for v in mean])
    with _cache_lock:
        _cache[key] = vectors
    return vectors


def detect_category(
    embedder: Embedder, image_vector: list[float], leaves: list[CategoryRef]
) -> Detection | None:
    if not leaves or not supports_text(embedder):
        return None
    try:
        vectors = _category_vectors(embedder, leaves)
    except VisionUnavailable:
        return None  # text side unavailable → search still works, just without the filter
    sims = [sum(a * b for a, b in zip(image_vector, v, strict=True)) for v in vectors]
    peak = max(sims)
    exps = [math.exp(LOGIT_SCALE * (s - peak)) for s in sims]
    total = sum(exps)
    probs = [e / total for e in exps]

    order = sorted(range(len(leaves)), key=lambda i: probs[i], reverse=True)
    best = order[0]
    runner_up = probs[order[1]] if len(order) > 1 else 0.0
    # A leaf must be confident AND clearly ahead: two near-equal leaves (e.g. handbag vs
    # crossbody) mean "some kind of bag", which the parent check below handles.
    if probs[best] >= LEAF_MIN_CONFIDENCE and probs[best] >= LEAF_MARGIN * runner_up:
        c = leaves[best]
        return Detection(c.slug, c.name_en, c.name_ar, "leaf", round(probs[best], 3))

    by_parent: dict[str, float] = {}
    for c, p in zip(leaves, probs, strict=True):
        if c.parent_slug:
            by_parent[c.parent_slug] = by_parent.get(c.parent_slug, 0.0) + p
    if by_parent:
        parent, conf = max(by_parent.items(), key=lambda kv: kv[1])
        if conf >= PARENT_MIN_CONFIDENCE:
            ref = next(c for c in leaves if c.parent_slug == parent)
            return Detection(
                parent, ref.parent_name_en or parent, ref.parent_name_ar or parent, "parent",
                round(conf, 3),
            )  # fmt: skip
    return None
