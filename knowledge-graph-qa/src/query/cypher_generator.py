"""
Cypher Generator — converts a natural language question into a Neo4j Cypher query.

Uses the LLM with a detailed schema prompt so it knows exactly what
nodes and relationships exist in the graph.
"""

from pydantic import BaseModel
from src.llm.llm_client import LLMClient


CYPHER_SCHEMA = """
Node labels:  Person | Team | Project | Service | Technology | Document | Role | Organization | Entity

Relationship types:
  (Person)  -[:WORKS_ON]->   (Project)
  (Person)  -[:MEMBER_OF]->  (Team)
  (Person)  -[:MANAGES]->    (Person)
  (Person)  -[:REPORTS_TO]-> (Person)
  (Person)  -[:LEADS]->      (Team | Project)
  (Person)  -[:AUTHORED]->   (Document)
  (Person)  -[:HOLDS_ROLE]-> (Role)
  (Team)    -[:OWNS]->       (Service)
  (Team)    -[:PART_OF]->    (Organization)
  (Project) -[:DEPENDS_ON]-> (Service)
  (Project) -[:USES]->       (Technology)

All nodes have a .name property.
Relationships may have: source_doc, source_chunk_id, created_at
"""

CYPHER_SYSTEM_PROMPT = f"""You are an expert Neo4j Cypher query writer.
Convert natural language questions into valid Cypher queries.

Graph schema:
{CYPHER_SCHEMA}

Rules:
- Return ONLY the Cypher query. No explanation. No markdown code fences.
- Always use case-insensitive matching: toLower(n.name) = toLower($param)
- Use parameters ($name, $project, etc.) — never hardcode values in the query
- Always end with a RETURN clause with meaningful aliases
- Use DISTINCT to avoid duplicate results
- If the question is ambiguous, write a query that returns the most useful data"""


class CypherQuery(BaseModel):
    """Structured output for Cypher generation."""
    cypher:     str
    parameters: dict


class CypherGenerator:
    """
    Converts a plain English question into a parameterised Cypher query.

    Usage:
        gen = CypherGenerator(llm)
        result = gen.generate("Who works on Project X with Alice?")
        # result.cypher     -> Cypher string
        # result.parameters -> {"project": "Project X", "person": "Alice"}
    """

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def generate(self, question: str) -> CypherQuery:
        user_prompt = (
            f"Convert this question into a Cypher query with parameters:\n\n"
            f"Question: {question}\n\n"
            f"Return a JSON object with:\n"
            f"  'cypher':     the complete Cypher query string\n"
            f"  'parameters': a dict of parameter name -> value extracted from the question"
        )

        result = self.llm.extract(
            user_prompt=user_prompt,
            schema=CypherQuery,
            system_prompt=CYPHER_SYSTEM_PROMPT,
        )

        # Basic validation — must contain MATCH and RETURN
        cypher_upper = result.cypher.upper()
        if "MATCH" not in cypher_upper or "RETURN" not in cypher_upper:
            raise ValueError(f"Generated invalid Cypher: {result.cypher}")

        return result
