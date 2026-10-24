"""
Embedding provider (README: Vector Search Architecture).

Real path: sentence-transformers, running locally (no per-call API cost or
network dependency once the model is downloaded — a deliberate choice, since
embedding generation happens on every chunk of every uploaded document and
would get expensive fast against a hosted embeddings API).

Fallback path: a deterministic hash-based pseudo-embedding, used when
sentence-transformers isn't installed or its model hasn't been downloaded
(e.g. offline dev, CI, or this sandbox). It is NOT semantically meaningful —
two similar sentences will not reliably get similar vectors — it exists only
so the rest of the pipeline (chunk storage, retrieval plumbing, tests) can
run end to end without the ~90MB model download. Real retrieval quality
requires the real provider; see README.md's honesty note on this before
treating any retrieval results as meaningful while this fallback is active.
"""

from __future__ import annotations

import hashlib
import logging

import numpy as np

from apps.documents.models import EMBEDDING_DIM

logger = logging.getLogger(__name__)

_model = None
_MODEL_NAME = "all-MiniLM-L6-v2"  # 384-dim, matches EMBEDDING_DIM


def _get_model():
    global _model
    if _model is not None:
        return _model
    try:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(_MODEL_NAME)
        logger.info("Loaded sentence-transformers model '%s' for embeddings.", _MODEL_NAME)
    except Exception as exc:  # noqa: BLE001 — any failure (not installed, no network, etc) -> fallback
        logger.warning(
            "sentence-transformers unavailable (%s). Falling back to non-semantic hash embeddings — "
            "retrieval results will not be meaningful until this is fixed.",
            exc,
        )
        _model = False  # sentinel: "checked, unavailable" — avoids re-attempting the import every call
    return _model


def embed_text(text: str) -> list[float]:
    """Returns a single embedding vector for `text`."""
    return embed_batch([text])[0]


def embed_batch(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    model = _get_model()
    if model:
        vectors = model.encode(texts, normalize_embeddings=True)
        return [v.tolist() for v in vectors]
    return [_fallback_embedding(t) for t in texts]


def _fallback_embedding(text: str) -> list[float]:
    """Deterministic, dependency-free pseudo-embedding. Same input always
    produces the same vector (needed so re-processing a document doesn't
    silently change stored embeddings), but distances between vectors carry
    no semantic meaning — see module docstring.
    """
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    # Expand the 32-byte digest deterministically to EMBEDDING_DIM floats.
    rng = np.random.default_rng(seed=int.from_bytes(digest[:8], "big"))
    vector = rng.normal(size=EMBEDDING_DIM)
    vector = vector / np.linalg.norm(vector)  # normalize, consistent with real provider's normalize_embeddings=True
    return vector.tolist()
