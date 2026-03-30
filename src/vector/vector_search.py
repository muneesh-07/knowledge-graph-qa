"""
Vector Search — semantic fallback when Cypher returns no results.

When the graph query returns nothing (entity not found, wrong spelling,
question type doesn't map to a known Cypher pattern), this module:

1. Embeds the question
2. Finds the top-K most semantically similar nodes via the Neo4j vector index
3. Fetches their 1-hop neighbourhood (connected nodes + relationships)
4. Returns subgraph context for the LLM to answer from

This means the system NEVER returns "no results" for a reasonable question —
it always finds the closest match and explains what it found.
"""

from __future__ import annotations
from src.graph.neo4j_client import Neo4jClient
from src.vector.embedder import embed_text


class VectorSearch:
    """
    Semantic fallback search over the Neo4j vector index.

    Usage:
        vs = VectorSearch(db)
        context = vs.search("Who works with Alice on authentication?")
    """

    def __init__(self, db: Neo4jClient, top_k: int = 5):
        self.db    = db
        self.top_k = top_k

    def search(self, question: str) -> list[dict]:
        """
        Embed the question and find the most relevant nodes.
        Returns a list of result dicts with name, type, score, neighbours.
        """
        embedding = embed_text(question)
        top_nodes = self.db.vector_search(embedding, top_k=self.top_k)

        if not top_nodes:
            return []

        # Expand each top node to include its immediate neighbours
        enriched = []
        for node in top_nodes:
            neighbours = self._get_neighbours(node["name"])
            enriched.append({
                "name":        node["name"],
                "type":        node["type"],
                "score":       round(node["score"], 4),
                "description": node.get("description"),
                "neighbours":  neighbours,
            })

        return enriched

    def _get_neighbours(self, name: str) -> list[dict]:
        """Fetch 1-hop neighbourhood of a node — who/what it connects to."""
        rows = self.db.query("""
            MATCH (n {name: $name})-[r]->(m)
            RETURN type(r)       AS relationship,
                   m.name        AS neighbour,
                   labels(m)[0]  AS neighbour_type
            LIMIT 10
        """, {"name": name})
        return rows

    def format_as_context(self, results: list[dict]) -> str:
        """Convert vector search results into an LLM-readable context string."""
        if not results:
            return "No relevant entities found."

        lines = ["Semantically similar entities found:"]
        for r in results:
            lines.append(f"\n• {r['type']}: {r['name']} (similarity: {r['score']})")
            if r.get("description"):
                lines.append(f"  Description: {r['description']}")
            if r.get("neighbours"):
                for nb in r["neighbours"][:5]:
                    lines.append(
                        f"  → [{nb['relationship']}] {nb['neighbour_type']}: {nb['neighbour']}"
                    )
        return "\n".join(lines)
