"""
Entity & Relationship Extractor.
Uses Pydantic structured outputs so the LLM is forced to return
valid, schema-conforming JSON — no regex parsing needed.
"""

from src.llm.llm_client import LLMClient
from src.extraction.schema import ExtractionResult, ENTITY_TYPES, RELATION_TYPES


SYSTEM_PROMPT = f"""You are an expert knowledge graph builder for company documents.
Your job is to extract named entities and the relationships between them.

Entity types you must use: {', '.join(ENTITY_TYPES)}
Relationship types you must use: {', '.join(RELATION_TYPES)}

Rules:
- Only extract entities explicitly mentioned in the text
- Only extract relationships that are clearly stated, not implied
- Use the exact name as written in the text (do not normalise spelling)
- If no entities or relationships are found, return empty lists
- Do not hallucinate information not present in the text"""


class EntityExtractor:
    """
    Reads one chunk and returns a validated ExtractionResult
    with entities and relationships.

    Usage:
        extractor = EntityExtractor(llm_client)
        result    = extractor.extract(chunk)
        # result.entities      -> list[ExtractedEntity]
        # result.relationships -> list[ExtractedRelationship]
    """

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def extract(self, chunk: dict) -> ExtractionResult:
        """
        Extract entities and relationships from one document chunk.
        Attaches source provenance to every relationship for traceability.
        """
        user_prompt = (
            f"Extract all entities and relationships from this text:\n\n"
            f"{chunk['text']}"
        )

        try:
            result = self.llm.extract(
                user_prompt=user_prompt,
                schema=ExtractionResult,
                system_prompt=SYSTEM_PROMPT,
            )

            # Attach source chunk info to every relationship
            for rel in result.relationships:
                if rel.properties is None:
                    rel.properties = {}
                rel.properties["source_chunk_id"] = chunk["chunk_id"]
                rel.properties["source_doc"]      = chunk["source"]

            return result

        except Exception as e:
            print(f"[Extractor] Warning — chunk {chunk['chunk_id']} failed: {e}")
            return ExtractionResult(entities=[], relationships=[])
