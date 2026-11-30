"""Image → vector. One process-wide model instance, loaded lazily or at startup.

`Embedder` is a small protocol so tests (and a future hosted model) can swap the
implementation without torch installed.
"""

from __future__ import annotations

import threading
from typing import Protocol

from PIL import Image

from app.core.config import get_settings
from app.models.vision import EMBEDDING_DIM


class VisionUnavailable(RuntimeError):
    """The vision model (or its dependencies) can't be loaded on this server."""


class Embedder(Protocol):
    model_name: str
    dim: int

    def embed_images(self, images: list[Image.Image]) -> list[list[float]]:
        """L2-normalized vectors, one per image."""
        ...


class OpenClipEmbedder:
    def __init__(self, model_name: str) -> None:
        try:
            import open_clip
            import torch
        except ImportError as exc:  # pragma: no cover - depends on install
            raise VisionUnavailable(
                'Vision dependencies missing: pip install -e ".[vision]"'
            ) from exc

        self.model_name = model_name
        self._torch = torch
        try:
            model, _, preprocess = open_clip.create_model_and_transforms(model_name)
        except (OSError, RuntimeError, ValueError) as exc:
            # Download failure, out of memory, unknown model id… Image search is optional:
            # surface it as unavailable instead of taking the whole API down.
            raise VisionUnavailable(f"Could not load {model_name}: {exc}") from exc
        model.eval()
        self._model = model
        self._preprocess = preprocess
        self._open_clip = open_clip
        self._tokenizer = None  # loaded on first text use; optional (needs `transformers`)
        with torch.no_grad():
            probe = self._model.encode_image(
                self._preprocess(Image.new("RGB", (64, 64))).unsqueeze(0)
            )
        self.dim = int(probe.shape[-1])
        if self.dim != EMBEDDING_DIM:
            raise VisionUnavailable(
                f"{model_name} produces {self.dim}-d vectors; the database column is "
                f"{EMBEDDING_DIM}-d. Choose a {EMBEDDING_DIM}-d model or add a migration."
            )

    def embed_images(self, images: list[Image.Image]) -> list[list[float]]:
        torch = self._torch
        batch = torch.stack([self._preprocess(img) for img in images])
        with torch.no_grad():
            feats = self._model.encode_image(batch)
            feats = feats / feats.norm(dim=-1, keepdim=True)
        return feats.cpu().tolist()

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Text vectors in the same space as images — used for zero-shot category detection.

        Raises VisionUnavailable if the text tokenizer can't be loaded; callers treat that as
        "no category detection", never as a failed search.
        """
        torch = self._torch
        if self._tokenizer is None:
            try:
                self._tokenizer = self._open_clip.get_tokenizer(self.model_name)
            except Exception as exc:  # noqa: BLE001 — e.g. ModuleNotFoundError: transformers
                raise VisionUnavailable(f"Text tokenizer unavailable: {exc}") from exc
        with torch.no_grad():
            feats = self._model.encode_text(self._tokenizer(texts))
            feats = feats / feats.norm(dim=-1, keepdim=True)
        return feats.cpu().tolist()


_lock = threading.Lock()
_instance: Embedder | None = None


def get_embedder() -> Embedder:
    """FastAPI dependency and worker entry point. Thread-safe lazy load."""
    global _instance
    if _instance is None:
        with _lock:
            if _instance is None:
                _instance = OpenClipEmbedder(get_settings().vision_model)
    return _instance
