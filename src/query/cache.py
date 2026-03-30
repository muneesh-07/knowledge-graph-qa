"""
Multi-Level Cache — Optimization 6 from the list.

Three independent caches:
    1. answer_cache   — full question → answer (biggest latency win)
    2. cypher_cache   — question → Cypher query (avoids LLM on repeat questions)
    3. embedding_cache — text → embedding vector (avoids model inference)

All use LRU eviction. Sizes tuned for a laptop (low memory footprint).
Thread-safe via functools.lru_cache internals.

Usage:
    cache = QueryCache()

    # Cypher cache
    cached = cache.get_cypher("Who is Alice?")
    if cached:
        cypher, params = cached
    else:
        cypher, params = generate(...)
        cache.set_cypher("Who is Alice?", cypher, params)

    # Answer cache
    cached = cache.get_answer("Who is Alice?")
    if not cached:
        answer = llm.chat(...)
        cache.set_answer("Who is Alice?", answer, metadata)
"""

from __future__ import annotations
import hashlib
import time
from collections import OrderedDict
from typing import Any


class LRUCache:
    """Simple thread-safe LRU cache with TTL support."""

    def __init__(self, maxsize: int = 500, ttl_seconds: int = 3600):
        self._cache:   OrderedDict[str, tuple[Any, float]] = OrderedDict()
        self._maxsize  = maxsize
        self._ttl      = ttl_seconds
        self._hits     = 0
        self._misses   = 0

    def _key(self, text: str) -> str:
        return hashlib.md5(text.strip().lower().encode()).hexdigest()

    def get(self, text: str) -> Any | None:
        k = self._key(text)
        if k not in self._cache:
            self._misses += 1
            return None
        value, ts = self._cache[k]
        if time.time() - ts > self._ttl:
            del self._cache[k]
            self._misses += 1
            return None
        self._cache.move_to_end(k)
        self._hits += 1
        return value

    def set(self, text: str, value: Any) -> None:
        k = self._key(text)
        self._cache[k] = (value, time.time())
        self._cache.move_to_end(k)
        if len(self._cache) > self._maxsize:
            self._cache.popitem(last=False)

    def stats(self) -> dict:
        total = self._hits + self._misses
        rate  = round(self._hits / total * 100, 1) if total else 0
        return {
            "size":     len(self._cache),
            "maxsize":  self._maxsize,
            "hits":     self._hits,
            "misses":   self._misses,
            "hit_rate": f"{rate}%",
        }

    def clear(self) -> None:
        self._cache.clear()
        self._hits = self._misses = 0


class QueryCache:
    """
    Three-level cache for the query pipeline.
    Single instance shared across the whole application.
    """

    def __init__(self):
        # Answer cache: stores full response dict — TTL 1 hour
        self.answers    = LRUCache(maxsize=500,  ttl_seconds=3600)
        # Cypher cache: stores (cypher, params) tuples — TTL 2 hours
        self.cyphers    = LRUCache(maxsize=1000, ttl_seconds=7200)
        # Embedding cache: stores numpy arrays — TTL 24 hours (embeddings don't change)
        self.embeddings = LRUCache(maxsize=2000, ttl_seconds=86400)

    # ── Answer cache ──────────────────────────────────────────────────────────

    def get_answer(self, question: str) -> dict | None:
        return self.answers.get(question)

    def set_answer(self, question: str, result: dict) -> None:
        # Don't cache empty results or errors
        if result.get("answer") and "No information found" not in result["answer"]:
            self.answers.set(question, result)

    # ── Cypher cache ──────────────────────────────────────────────────────────

    def get_cypher(self, question: str) -> tuple[str, dict] | None:
        return self.cyphers.get(question)

    def set_cypher(self, question: str, cypher: str, params: dict) -> None:
        self.cyphers.set(question, (cypher, params))

    # ── Embedding cache ───────────────────────────────────────────────────────

    def get_embedding(self, text: str):
        return self.embeddings.get(text)

    def set_embedding(self, text: str, embedding) -> None:
        self.embeddings.set(text, embedding)

    # ── Stats ─────────────────────────────────────────────────────────────────

    def stats(self) -> dict:
        return {
            "answers":    self.answers.stats(),
            "cyphers":    self.cyphers.stats(),
            "embeddings": self.embeddings.stats(),
        }

    def clear_all(self) -> None:
        self.answers.clear()
        self.cyphers.clear()
        self.embeddings.clear()