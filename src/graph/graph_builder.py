"""
Graph Builder — now writes vector embeddings alongside every entity node.

Changes from original:
- Accepts optional SentenceTransformer for embedding generation
- Batch-encodes all entity names per document in one model call
- Writes embedding to Neo4j immediately after creating the node
- Falls back gracefully if no embedder is provided (original behaviour)
"""

import numpy as np
from src.graph.neo4j_client import Neo4jClient
from src.extraction.schema import ExtractionResult


class GraphBuilder:
    """
    Writes ExtractionResults to Neo4j including vector embeddings.

    Usage (with embeddings):
        from sentence_transformers import SentenceTransformer
        embedder = SentenceTransformer("all-MiniLM-L6-v2")
        builder  = GraphBuilder(db, embedder=embedder)
        builder.write(result)

    Usage (without embeddings — original behaviour):
        builder = GraphBuilder(db)
        builder.write(result)
    """

    def __init__(self, db: Neo4jClient, embedder=None):
        self.db      = db
        self.embedder = embedder   # SentenceTransformer instance or None

    def write(self, result: ExtractionResult, source_doc: str = ""):
        if not result.entities and not result.relationships:
            return

        # Build name -> type map from this batch
        entity_type_map = {e.name: e.type for e in result.entities}

        # ── Batch-embed all entity names in ONE call ──────────────────────
        embeddings: dict[str, list[float]] = {}
        if self.embedder and result.entities:
            names  = [e.name for e in result.entities]
            vecs   = self.embedder.encode(names, batch_size=64,
                                          convert_to_numpy=True,
                                          show_progress_bar=False)
            embeddings = {name: vec.tolist() for name, vec in zip(names, vecs)}

        # ── Write entities ────────────────────────────────────────────────
        for entity in result.entities:
            props = {}
            if entity.description:
                props["description"] = entity.description
            if source_doc:
                props["source_doc"] = source_doc

            self.db.create_entity(entity.name, entity.type, props)

            # Store embedding if available
            if entity.name in embeddings:
                self.db.store_embedding(entity.name, entity.type,
                                        embeddings[entity.name])

        # ── Write relationships ───────────────────────────────────────────
        for rel in result.relationships:
            source_type = entity_type_map.get(rel.source, "Entity")
            target_type = entity_type_map.get(rel.target, "Entity")

            self.db.create_relationship(
                source_name=rel.source, source_type=source_type,
                target_name=rel.target, target_type=target_type,
                rel_type=rel.type,
                properties=rel.properties or {},
            )

    def write_batch(self, results: list[ExtractionResult],
                    source_doc: str = "") -> dict:
        total_e, total_r = 0, 0
        for result in results:
            self.write(result, source_doc=source_doc)
            total_e += len(result.entities)
            total_r += len(result.relationships)
        return {"entities_written": total_e, "relationships_written": total_r}
