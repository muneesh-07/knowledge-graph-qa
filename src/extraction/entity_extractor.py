"""
Entity & Relationship Extractor.
Uses Pydantic structured outputs so the LLM is forced to return
valid, schema-conforming JSON — no regex parsing needed.
"""

from src.llm.llm_client import LLMClient
from src.extraction.schema import ExtractionResult, ENTITY_TYPES, RELATION_TYPES


SYSTEM_PROMPT = f"""You are an expert knowledge graph builder for company documents.
Your job is to extract named entities and the relationships between them.

Entity types you must use (choose the closest match):
{', '.join(ENTITY_TYPES)}

Relationship types — you MUST use ONLY these exact strings, no other words:
{chr(10).join(f'  {r}' for r in RELATION_TYPES)}

CRITICAL — relationship type rules:
- A team lead or tech lead -> use LEADS (not "Team Lead", not "Leader")
- A manager over someone  -> use MANAGES (not "Manager", not "Supervises")
- A person in a team      -> use MEMBER_OF (not "Member", not "Belongs To")
- A person on a project   -> use WORKS_ON (not "Working On", not "Contributor")
- A team that owns service -> use OWNS (not "Responsible For", not "Maintains")
- A project needing service -> use DEPENDS_ON (not "Requires", not "Depends")
- A person who wrote a doc  -> use AUTHORED (not "Wrote", not "Created")
- A project that uses tech  -> use USES (not "Built With", not "Utilizes")

Examples:
  "Alice leads the Platform Team"  -> source:Alice, type:LEADS, target:Platform Team
  "Bob manages Carol"              -> source:Bob, type:MANAGES, target:Carol
  "Carol is on the Data Team"      -> source:Carol, type:MEMBER_OF, target:Data Team
  "Dave works on Project X"        -> source:Dave, type:WORKS_ON, target:Project X

Rules:
- Only extract entities and relationships explicitly in the text
- Use the exact name as written in the text
- If nothing found, return empty lists
- Do not hallucinate information"""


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
