"""Compares topics by meaning, on this computer. Nothing is sent anywhere; only the model is downloaded, once."""

import logging
from typing import TYPE_CHECKING

from app.shared.config import get_config

if TYPE_CHECKING:
    from fastembed import TextEmbedding

log = logging.getLogger(__name__)
MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def load_model() -> "TextEmbedding | None":
    """None when it cannot be downloaded: then topics are compared by their words only."""
    from fastembed import TextEmbedding  # slow to import, and only the scout needs it

    try:
        return TextEmbedding(MODEL, cache_dir=str(get_config().data_dir / "cache" / "models"))
    except (OSError, ValueError, RuntimeError) as e:
        log.warning("topics are compared by words only, the meaning model did not load: %s", type(e).__name__)
        return None


class Meaning:
    """Lives as long as one batch, so its memory is free again before a render starts."""

    def __init__(self, known: list[str]) -> None:
        self._model = load_model() if known else None
        self._known = self._embed(known)

    def add(self, topic: str) -> None:
        self._known += self._embed([topic])

    def scores(self, topic: str) -> list[float]:
        """Closeness to every known topic, in order. Empty without a model."""
        return [
            sum(a * b for a, b in zip(mine, other, strict=True))
            for mine in self._embed([topic])
            for other in self._known
        ]

    def _embed(self, texts: list[str]) -> list[list[float]]:
        if self._model is None:
            return []
        vectors = [[float(x) for x in vector] for vector in self._model.embed(texts)]
        lengths = [sum(x * x for x in v) ** 0.5 for v in vectors]
        return [[x / length for x in v] for v, length in zip(vectors, lengths, strict=True)]
