"""
Entity Resolver — Optimization 4: Embedding + DBSCAN Clustering.

Upgrade from cosine threshold comparison to DBSCAN clustering.

Why DBSCAN is better than threshold comparison:
    - Threshold: compares each new entity against every known entity one by one
    - DBSCAN: groups ALL entities of the same type into clusters at once,
      then picks the most frequent name in each cluster as the canonical name

Result: catches groups like ["Alice Johnson", "A. Johnson", "Alice J.",
"Dr. Alice Johnson"] that pairwise comparison misses because A.Johnson
vs Alice J. score < 0.88, but both are near Alice Johnson.

Algorithm:
    1. Collect all entity names of the same type
    2. Batch-embed them all
    3. Run DBSCAN (eps=0.15 in cosine distance space ≈ similarity > 0.85)
    4. For each cluster, pick the longest name as canonical
    5. Map all variants to that canonical name
"""

from __future__ import annotations
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.cluster import DBSCAN
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize

from src.extraction.schema import ExtractionResult, ExtractedEntity


class EntityResolver:
    """
    Deduplicates entity names using DBSCAN clustering on embeddings.

    Two modes:
    - Online mode (during ingestion): fast cosine threshold per entity,
      building up a registry as documents are processed.
    - Cluster mode (post-ingestion): run DBSCAN over the full registry
      to find and merge any remaining duplicates.

    Usage:
        resolver = EntityResolver()
        result   = resolver.resolve(result)   # online, during ingestion

        # Optional: run after all docs ingested for deeper dedup
        mappings = resolver.cluster_all()
        print(mappings)  # {"A. Johnson": "Alice Johnson", ...}
    """

    def __init__(self, threshold: float = 0.85, eps: float = 0.15):
        self.threshold = threshold
        self.eps       = eps       # DBSCAN epsilon in cosine-distance space
        self.model     = SentenceTransformer("all-MiniLM-L6-v2")
        # {entity_type: {canonical_name: np.ndarray}}
        self.registry: dict[str, dict[str, np.ndarray]] = {}

    # ── Public API ────────────────────────────────────────────────────────────

    def resolve(self, result: ExtractionResult) -> ExtractionResult:
        """Online resolution during ingestion — fast cosine threshold."""
        if not result.entities:
            return result

        for entity in result.entities:
            entity.name = self._normalise(entity.name)

        names      = [e.name for e in result.entities]
        embeddings = self.model.encode(names, batch_size=64,
                                       convert_to_numpy=True,
                                       show_progress_bar=False)

        name_map: dict[str, str] = {}
        for entity, emb in zip(result.entities, embeddings):
            canonical         = self._resolve_one(entity, emb)
            name_map[entity.name] = canonical
            entity.name       = canonical

        for rel in result.relationships:
            rel.source = name_map.get(rel.source, rel.source)
            rel.target = name_map.get(rel.target, rel.target)

        return result

    def cluster_all(self) -> dict[str, dict[str, str]]:
        """
        Post-ingestion DBSCAN clustering over the full registry.
        Returns a mapping dict: {variant_name: canonical_name} per type.
        Call this after all documents are ingested for deeper deduplication.
        """
        all_mappings: dict[str, dict[str, str]] = {}

        for etype, reg in self.registry.items():
            if len(reg) < 2:
                continue

            names      = list(reg.keys())
            embeddings = np.array(list(reg.values()))

            # Normalise for cosine distance
            normed = normalize(embeddings)

            # DBSCAN in cosine-distance space
            # eps=0.15 ≈ cosine similarity > 0.85
            labels = DBSCAN(
                eps=self.eps,
                min_samples=1,
                metric="cosine",
            ).fit_predict(normed)

            # Build cluster → names mapping
            clusters: dict[int, list[str]] = {}
            for name, label in zip(names, labels):
                clusters.setdefault(label, []).append(name)

            # Pick canonical name: longest name in cluster (most descriptive)
            mappings: dict[str, str] = {}
            for label, cluster_names in clusters.items():
                canonical = max(cluster_names, key=len)
                for name in cluster_names:
                    if name != canonical:
                        mappings[name] = canonical

            if mappings:
                all_mappings[etype] = mappings
                # Update registry to use canonical names
                for variant, canonical in mappings.items():
                    if variant in reg and canonical in reg:
                        del reg[variant]

        return all_mappings

    def stats(self) -> dict[str, list[str]]:
        return {t: list(names.keys()) for t, names in self.registry.items()}

    # ── Internal ──────────────────────────────────────────────────────────────

    def _normalise(self, name: str) -> str:
        return " ".join(name.strip().split())

    def _resolve_one(self, entity: ExtractedEntity, embedding: np.ndarray) -> str:
        etype = entity.type
        if etype not in self.registry:
            self.registry[etype] = {}
        reg = self.registry[etype]

        if not reg:
            reg[entity.name] = embedding
            return entity.name

        known_names  = list(reg.keys())
        known_embs   = np.array(list(reg.values()))
        sims         = cosine_similarity(embedding.reshape(1, -1), known_embs)[0]
        best_idx     = int(np.argmax(sims))

        if float(sims[best_idx]) >= self.threshold:
            return known_names[best_idx]

        reg[entity.name] = embedding
        return entity.name