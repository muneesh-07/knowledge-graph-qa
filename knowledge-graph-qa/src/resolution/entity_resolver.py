"""
Entity Resolver — deduplicates entity names before writing to Neo4j.

Problem: The LLM may extract "Alice", "Alice Johnson", "Alice J." as three
separate entities. This module merges them into one canonical name.

Strategy: embedding cosine similarity within the same entity type.
Threshold 0.88 means names must be very similar to merge.
"""

import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

from src.extraction.schema import ExtractionResult, ExtractedEntity


class EntityResolver:
    """
    Maintains a registry of canonical entity names.
    For each new entity, checks if a similar one already exists (same type).
    If similarity >= threshold, maps to the existing canonical name.

    Usage:
        resolver = EntityResolver()
        result   = resolver.resolve(extraction_result)
        # Returns same ExtractionResult with normalised entity names
    """

    def __init__(self, threshold: float = 0.88):
        self.threshold = threshold
        # Free local embedding model — no API needed
        self.model    = SentenceTransformer("all-MiniLM-L6-v2")
        # Registry: {entity_type: {canonical_name: embedding}}
        self.registry: dict[str, dict[str, np.ndarray]] = {}

    def resolve(self, result: ExtractionResult) -> ExtractionResult:
        """
        Resolve all entities in the result.
        Updates relationship source/target names to match canonical names.
        """
        # Build a name→canonical map for this batch
        name_map: dict[str, str] = {}

        for entity in result.entities:
            canonical = self._resolve_entity(entity)
            name_map[entity.name] = canonical
            entity.name = canonical      # update in-place

        # Apply the same mapping to relationship endpoints
        for rel in result.relationships:
            rel.source = name_map.get(rel.source, rel.source)
            rel.target = name_map.get(rel.target, rel.target)

        return result

    def _resolve_entity(self, entity: ExtractedEntity) -> str:
        entity_type = entity.type

        if entity_type not in self.registry:
            self.registry[entity_type] = {}

        registry_for_type = self.registry[entity_type]

        # First entity of this type — add directly
        if not registry_for_type:
            embedding = self._embed(entity.name)
            registry_for_type[entity.name] = embedding
            return entity.name

        # Compare new entity against all known names of same type
        new_embedding        = self._embed(entity.name)
        known_names          = list(registry_for_type.keys())
        known_embeddings     = np.array(list(registry_for_type.values()))

        similarities = cosine_similarity(
            new_embedding.reshape(1, -1),
            known_embeddings
        )[0]

        best_idx   = int(np.argmax(similarities))
        best_score = float(similarities[best_idx])

        if best_score >= self.threshold:
            # Map to existing canonical name
            return known_names[best_idx]
        else:
            # New unique entity — add to registry
            registry_for_type[entity.name] = new_embedding
            return entity.name

    def _embed(self, text: str) -> np.ndarray:
        return self.model.encode(text, convert_to_numpy=True)

    def stats(self) -> dict:
        return {
            entity_type: list(names.keys())
            for entity_type, names in self.registry.items()
        }
