"""
Embedder — generates 384-dim sentence embeddings using all-MiniLM-L6-v2.

Responsibilities:
  1. Embed entity names+descriptions for storage on Neo4j nodes
  2. Embed user questions for vector similarity search
  3. Batch embed lists efficiently (model.encode handles batching internally)

The same model is reused for both entity resolution (EntityResolver) and
vector search — it is loaded ONCE and shared via singleton pattern to
avoid loading 80MB weights multiple times.
"""

from __future__ import annotations
import numpy as np
from sentence_transformers import SentenceTransformer

_MODEL_INSTANCE: SentenceTransformer | None = None
MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_DIM = 384


def get_model() -> SentenceTransformer:
    """Return the shared singleton model instance."""
    global _MODEL_INSTANCE
    if _MODEL_INSTANCE is None:
        print(f"[Embedder] Loading {MODEL_NAME}...")
        _MODEL_INSTANCE = SentenceTransformer(MODEL_NAME)
        print(f"[Embedder] Model loaded — {EMBEDDING_DIM}d embeddings")
    return _MODEL_INSTANCE


def embed_text(text: str) -> list[float]:
    """Embed a single string. Returns a plain list[float] for JSON/Neo4j compat."""
    model = get_model()
    vec: np.ndarray = model.encode(text, convert_to_numpy=True, normalize_embeddings=True)
    return vec.tolist()


def embed_batch(texts: list[str]) -> list[list[float]]:
    """
    Embed multiple strings in one forward pass — much faster than calling
    embed_text() in a loop for large batches.
    """
    if not texts:
        return []
    model = get_model()
    vecs: np.ndarray = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        batch_size=64,
        show_progress_bar=False,
    )
    return vecs.tolist()


def cosine_similarity_single(a: list[float], b: list[float]) -> float:
    """Fast cosine similarity between two already-normalised vectors."""
    va = np.array(a, dtype=np.float32)
    vb = np.array(b, dtype=np.float32)
    return float(np.dot(va, vb))   # normalised → dot product == cosine sim
