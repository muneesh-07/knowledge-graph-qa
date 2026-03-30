"""
Query Engine — the GraphRAG orchestrator.

Flow:
  1. Natural language question
  2. LLM generates Cypher + parameters
  3. Execute Cypher against Neo4j
  4. Format subgraph results as context
  5. LLM generates a natural language answer
"""

from src.llm.llm_client import LLMClient
from src.graph.neo4j_client import Neo4jClient
from src.query.cypher_generator import CypherGenerator


ANSWER_SYSTEM_PROMPT = """You are a helpful assistant answering questions about a company's
people, projects, teams, and services using data retrieved from a knowledge graph.

Rules:
- Answer clearly and directly
- If the data shows no results, say "No information found for that query"
- Do not make up information not present in the provided data
- Keep answers concise — 1 to 3 sentences unless a list is appropriate"""


class QueryEngine:
    """
    End-to-end GraphRAG: question → Cypher → Neo4j → LLM answer.

    Usage:
        engine = QueryEngine(db, cypher_gen, llm)
        result = engine.answer("Who works on Project X with Alice?")
        print(result["answer"])
        print(result["cypher"])      # for debugging
        print(result["raw_results"]) # raw Neo4j rows
    """

    def __init__(self, db: Neo4jClient, cypher_gen: CypherGenerator, llm: LLMClient):
        self.db         = db
        self.cypher_gen = cypher_gen
        self.llm        = llm

    def answer(self, question: str) -> dict:
        # Step 1: Generate Cypher from question
        try:
            cypher_result = self.cypher_gen.generate(question)
            cypher        = cypher_result.cypher
            parameters    = cypher_result.parameters or {}
        except Exception as e:
            return {
                "answer":      f"Could not generate a graph query: {e}",
                "cypher":      "",
                "raw_results": [],
                "error":       str(e),
            }

        # Step 2: Execute against Neo4j
        try:
            raw_results = self.db.query(cypher, params=parameters)
        except Exception as e:
            return {
                "answer":      f"Query execution failed: {e}",
                "cypher":      cypher,
                "raw_results": [],
                "error":       str(e),
            }

        # Step 3: Format results as readable context
        if not raw_results:
            return {
                "answer":      "No information found in the knowledge graph for that question.",
                "cypher":      cypher,
                "raw_results": [],
            }

        context = self._format_context(raw_results)

        # Step 4: LLM generates natural language answer
        user_prompt = (
            f"Question: {question}\n\n"
            f"Data retrieved from knowledge graph:\n{context}\n\n"
            f"Answer the question based on this data."
        )

        answer = self.llm.chat(ANSWER_SYSTEM_PROMPT, user_prompt)

        return {
            "answer":      answer,
            "cypher":      cypher,
            "parameters":  parameters,
            "raw_results": raw_results,
        }

    def _format_context(self, results: list[dict]) -> str:
        """Convert Neo4j result rows into a readable string for the LLM."""
        lines = []
        for i, row in enumerate(results[:25], 1):   # cap at 25 rows
            parts = []
            for key, value in row.items():
                if value is not None:
                    parts.append(f"{key}: {value}")
            if parts:
                lines.append(f"{i}. {' | '.join(parts)}")
        return "\n".join(lines)
