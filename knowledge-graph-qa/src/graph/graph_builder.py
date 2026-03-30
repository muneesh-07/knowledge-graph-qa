"""
Graph Builder — takes ExtractionResult objects and writes them to Neo4j.

This is the bridge between the extraction pipeline and the database.
It handles entity type lookup so relationships know what node labels to use.
"""

from src.graph.neo4j_client import Neo4jClient
from src.extraction.schema import ExtractionResult


class GraphBuilder:
    """
    Writes extraction results into Neo4j.

    Usage:
        builder = GraphBuilder(db)
        builder.write(extraction_result)
    """

    def __init__(self, db: Neo4jClient):
        self.db = db

    def write(self, result: ExtractionResult, source_doc: str = ""):
        """
        Write all entities and relationships from one ExtractionResult to Neo4j.
        """
        # Build name -> type lookup from this batch
        entity_type_map = {
            entity.name: entity.type
            for entity in result.entities
        }

        # Write all entities first
        for entity in result.entities:
            props = {}
            if entity.description:
                props["description"] = entity.description
            if source_doc:
                props["source_doc"] = source_doc

            self.db.create_entity(
                name=entity.name,
                entity_type=entity.type,
                properties=props,
            )

        # Write all relationships
        for rel in result.relationships:
            source_type = entity_type_map.get(rel.source, "Entity")
            target_type = entity_type_map.get(rel.target, "Entity")

            # Sanitise rel_type — Neo4j relationship types can't have spaces
            rel_type = rel.type.upper().replace(" ", "_").replace("-", "_")

            self.db.create_relationship(
                source_name=rel.source,
                source_type=source_type,
                target_name=rel.target,
                target_type=target_type,
                rel_type=rel_type,
                properties=rel.properties or {},
            )

    def write_batch(self, results: list[ExtractionResult], source_doc: str = ""):
        """
        Write multiple ExtractionResults from the same document.
        """
        total_entities      = 0
        total_relationships = 0

        for result in results:
            self.write(result, source_doc=source_doc)
            total_entities      += len(result.entities)
            total_relationships += len(result.relationships)

        return {
            "entities_written":      total_entities,
            "relationships_written": total_relationships,
        }
