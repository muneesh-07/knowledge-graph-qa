"""
Re-ranking Layer — Optimization 9 from the list.

After retrieving results from graph traversal OR vector search,
this module scores and re-ranks them before passing to the LLM.

Scoring formula (hybrid):
    final_score = (
        0.5 * bm25_score          +   # keyword relevance
        0.3 * vector_similarity   +   # semantic relevance
        0.2 * graph_centrality        # how connected the node is
    )

Why this matters:
    Raw graph results are ordered by Neo4j's internal traversal —
    not by relevance to the question. The re-ranker ensures the
    most relevant results appear first in the LLM's context window,
    which directly improves answer quality.

Usage:
    reranker = Reranker()
    ranked   = reranker.rank(question="Who manages Alice?", results=raw_results)
"""

from __future__ import annotations
import re
import math


class Reranker:
    """
    Lightweight re-ranker — no external dependencies beyond numpy.
    Uses BM25-inspired term frequency scoring + vector score passthrough
    + a simple centrality heuristic based on result field count.
    """

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1   # BM25 term frequency saturation
        self.b  = b    # BM25 length normalisation

    def rank(
        self,
        question:     str,
        results:      list[dict],
        top_k:        int = 20,
    ) -> list[dict]:
        """
        Score and re-rank a list of result dicts from Neo4j or vector search.
        Each dict may have any keys — scoring is key-agnostic.

        Returns top_k results with an added '_score' field.
        """
        if not results:
            return results

        query_terms = self._tokenise(question)
        corpus      = [self._row_to_text(r) for r in results]
        avg_len     = sum(len(c.split()) for c in corpus) / len(corpus) if corpus else 1

        scored = []
        for row, doc_text in zip(results, corpus):
            bm25   = self._bm25_score(query_terms, doc_text, avg_len)
            vscore = float(row.get("score", 0))            # from vector search
            central = min(len(row), 5) / 5.0               # more fields = more connected
            final  = 0.5 * bm25 + 0.3 * vscore + 0.2 * central

            scored.append({**row, "_score": round(final, 4)})

        scored.sort(key=lambda x: x["_score"], reverse=True)
        return scored[:top_k]

    # ── Internal ──────────────────────────────────────────────────────────────

    def _tokenise(self, text: str) -> list[str]:
        return re.findall(r"[a-z0-9]+", text.lower())

    def _row_to_text(self, row: dict) -> str:
        """Flatten all string values in a result row into one document."""
        parts = []
        for v in row.values():
            if isinstance(v, str):
                parts.append(v)
            elif isinstance(v, list):
                parts.extend(str(i) for i in v if i)
        return " ".join(parts)

    def _bm25_score(self, query_terms: list[str], doc: str, avg_len: float) -> float:
        doc_terms = self._tokenise(doc)
        doc_len   = len(doc_terms) or 1
        tf_map    = {}
        for t in doc_terms:
            tf_map[t] = tf_map.get(t, 0) + 1

        score = 0.0
        for term in query_terms:
            tf = tf_map.get(term, 0)
            if tf == 0:
                continue
            # BM25 TF component (IDF simplified to 1.0 — single doc scoring)
            numerator   = tf * (self.k1 + 1)
            denominator = tf + self.k1 * (1 - self.b + self.b * doc_len / avg_len)
            score += numerator / denominator

        # Normalise to 0-1 range (approximate)
        return min(score / (len(query_terms) * 2 + 1), 1.0)