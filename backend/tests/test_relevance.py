"""Zero-shot category detection with a stand-in text/image model (no torch needed)."""

import math

from app.vision.relevance import PROMPT_NOUNS, CategoryRef, detect_category, supports_text

LEAVES = [
    CategoryRef("t-shirts", "T-shirts", "تيشيرتات", "clothing", "Clothing", "ملابس"),
    CategoryRef("trousers", "Trousers", "بناطيل", "clothing", "Clothing", "ملابس"),
    CategoryRef("handbags", "Handbags", "شنط يد", "bags", "Bags", "شنط"),
    CategoryRef("crossbody", "Crossbody", "شنط كروس", "bags", "Bags", "شنط"),
]
DIM = 8


def unit(vec):
    n = math.sqrt(sum(v * v for v in vec))
    return [v / n for v in vec]


class StubModel:
    """Each leaf's prompts map to its own axis, so similarity is fully controlled."""

    model_name = "stub-text-image"

    def embed_images(self, images):
        raise NotImplementedError

    def embed_texts(self, texts):
        out = []
        for t in texts:
            axis = next(i for i, c in enumerate(LEAVES) if PROMPT_NOUNS[c.slug] in t)
            v = [0.0] * DIM
            v[axis] = 1.0
            out.append(v)
        return out


def test_confident_leaf_is_detected() -> None:
    image = unit([0.9, 0.1, 0.0, 0.0, 0.1, 0, 0, 0])  # clearly a t-shirt
    d = detect_category(StubModel(), image, LEAVES)
    assert (d.slug, d.level, d.name_ar) == ("t-shirts", "leaf", "تيشيرتات")
    assert d.confidence > 0.9


def test_ambiguous_leaves_fall_back_to_parent() -> None:
    image = unit([0.0, 0.0, 0.7, 0.7, 0.2, 0, 0, 0])  # a bag, but which kind is unclear
    d = detect_category(StubModel(), image, LEAVES)
    assert (d.slug, d.level, d.name_en) == ("bags", "parent", "Bags")


def test_no_confident_match_returns_none() -> None:
    image = unit([0.5, 0.5, 0.5, 0.5, 0, 0, 0, 0])  # equally like everything
    assert detect_category(StubModel(), image, LEAVES) is None


def test_models_without_text_support_skip_detection() -> None:
    class ImageOnly:
        model_name = "image-only"

    assert not supports_text(ImageOnly())
    assert detect_category(ImageOnly(), [1.0] * DIM, LEAVES) is None


def test_cutoff_stops_at_a_clear_break() -> None:
    from app.vision.relevance import similarity_cutoff

    # The real navy-dress probe: one strong match, then a 0.16 drop.
    assert similarity_cutoff([0.89, 0.73, 0.73, 0.71, 0.70]) == 0.89


def test_cutoff_keeps_a_close_cluster() -> None:
    from app.vision.relevance import similarity_cutoff

    sims = [0.93, 0.90, 0.88, 0.86, 0.70]
    cut = similarity_cutoff(sims)
    assert [s for s in sims if s >= cut] == [0.93, 0.90, 0.88, 0.86]  # 0.70 below the window


def test_cutoff_falls_back_to_window_without_a_break() -> None:
    from app.vision.relevance import SIMILARITY_WINDOW, similarity_cutoff

    sims = [0.90, 0.86, 0.82, 0.78, 0.74, 0.70]
    assert similarity_cutoff(sims) == 0.90 - SIMILARITY_WINDOW
