"""
Cypher Generator — fixed and hardened.

Changes from original:
- Stricter prompt: explicit rule against {name: toLower()} pattern (the bug)
- Correct example shown in prompt so LLM follows it
- Post-generation validator rejects queries using the bad pattern
  and auto-retries once with a corrected prompt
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
"""

CYPHER_SYSTEM_PROMPT = f"""You are an expert Neo4j Cypher query writer.
Convert natural language questions into valid Cypher queries.

Graph schema:
{CYPHER_SCHEMA}

━━━ STRICT RULES — read carefully ━━━

RULE 1 — NEVER put function calls inside property filters.
  ✗ WRONG:  MATCH (n:Person {{name: toLower($name)}})
  ✗ WRONG:  MATCH (n {{name: toLower($x)}})
  ✓ CORRECT: MATCH (n:Person) WHERE toLower(n.name) = toLower($name)

RULE 2 — ALWAYS use WHERE clause for all name filtering.
RULE 3 — Return ONLY the Cypher string. No explanation. No markdown.
RULE 4 — Always use DISTINCT to avoid duplicate rows.
RULE 5 — Use parameters ($name, $org etc) extracted from the question.

━━━ EXAMPLES — follow these exactly ━━━

Q: What organizations is Andrew Kiss associated with?
A:
MATCH (p:Person)-[r]->(o)
WHERE toLower(p.name) = toLower($name)
RETURN DISTINCT labels(o)[0] AS type, o.name AS name

Q: Who works on Project X with Alice?
A:
MATCH (p:Person)-[:WORKS_ON]->(proj:Project)
WHERE toLower(proj.name) = toLower($project)
AND toLower(p.name) <> toLower($person)
RETURN DISTINCT p.name AS colleague

Q: List all people in the knowledge graph
A:
MATCH (p:Person)
RETURN p.name AS name
ORDER BY p.name
LIMIT 50"""


class CypherQuery(BaseModel):
    cypher:     str
    parameters: dict


class CypherGenerator:
    """
    Converts a plain English question to a parameterised Cypher query.
    Validates output and auto-retries once if the bad pattern is detected.
    """

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def generate(self, question: str) -> CypherQuery:
        result = self._generate_once(question)

        if self._has_inline_function(result.cypher):
            # Force correction — be very explicit
            correction = (
                f"WRONG Cypher was generated: {result.cypher}\n\n"
                f"The error: property filter contains a function call like "
                f"{{name: toLower(x)}} which is INVALID in Neo4j.\n\n"
                f"Rewrite it correctly using WHERE clause:\n"
                f"MATCH (n:Person) WHERE toLower(n.name) = toLower($name)\n\n"
                f"Original question: {question}"
            )
            result = self._generate_once(correction)

        cypher_upper = result.cypher.upper()
        if "MATCH" not in cypher_upper or "RETURN" not in cypher_upper:
            raise ValueError(f"Invalid Cypher: {result.cypher}")

        return result

    def _generate_once(self, question: str) -> CypherQuery:
        user_prompt = (
            f"Convert this question into a Cypher query with parameters:\n\n"
            f"Question: {question}\n\n"
            f"Return JSON with:\n"
            f"  'cypher':     the complete Cypher query string\n"
            f"  'parameters': dict of parameter_name -> value from the question"
        )
        return self.llm.extract(
            user_prompt=user_prompt,
            schema=CypherQuery,
            system_prompt=CYPHER_SYSTEM_PROMPT,
        )

    @staticmethod
    def _has_inline_function(cypher: str) -> bool:
        """Detect ANY function call inside a property filter {}"""
        import re
        # Matches: {anyProp: anyFunction(...)} or {name: toLower(...)}
        return bool(re.search(r'\{[^}]*\w+\s*\([^)]*\)[^}]*\}', cypher))
