"""
Neo4j client — connects to Neo4j Desktop.
Handles nodes, relationships, vector index, and Cypher queries.
"""

import os
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()


class Neo4jClient:

    def __init__(self):
        uri          = os.getenv("NEO4J_URI",      "bolt://localhost:7687")
        user         = os.getenv("NEO4J_USER",     "neo4j")
        password     = os.getenv("NEO4J_PASSWORD", "KGpassword123")
        self.db_name = os.getenv("NEO4J_DATABASE", "neo4j")   # pin database

        self.driver = GraphDatabase.driver(
            uri, auth=(user, password),
            max_connection_pool_size=10,
            connection_timeout=30,
        )
        self.driver.verify_connectivity()
        print(f"[Neo4j] Connected at {uri} → database: {self.db_name}")

    def _session(self):
        """Always open a session pinned to the correct database."""
        return self.driver.session(database=self.db_name)

    # ── Indexes ───────────────────────────────────────────────────────────────

    def create_indexes(self):
        queries = [
            "CREATE INDEX person_name    IF NOT EXISTS FOR (n:Person)       ON (n.name)",
            "CREATE INDEX team_name      IF NOT EXISTS FOR (n:Team)         ON (n.name)",
            "CREATE INDEX project_name   IF NOT EXISTS FOR (n:Project)      ON (n.name)",
            "CREATE INDEX service_name   IF NOT EXISTS FOR (n:Service)      ON (n.name)",
            "CREATE INDEX tech_name      IF NOT EXISTS FOR (n:Technology)   ON (n.name)",
            "CREATE INDEX org_name       IF NOT EXISTS FOR (n:Organization) ON (n.name)",
        ]
        with self._session() as s:
            for q in queries:
                s.run(q)
        print("[Neo4j] Indexes ready")

    def create_vector_index(self, dimensions: int = 384):
        with self._session() as s:
            s.run(
                "CREATE VECTOR INDEX entity_embeddings IF NOT EXISTS "
                "FOR (n:Entity) ON n.embedding "
                "OPTIONS {indexConfig: {"
                "`vector.dimensions`: $dims, "
                "`vector.similarity_function`: 'cosine'"
                "}}",
                {"dims": dimensions},
            )
        print(f"[Neo4j] Vector index ready (dim={dimensions})")

    # ── Writes ────────────────────────────────────────────────────────────────

    def create_entity(self, name: str, entity_type: str, properties: dict = None):
        props = properties or {}
        with self._session() as s:
            s.run(
                f"MERGE (n:{entity_type}:Entity {{name: $name}}) "
                "ON CREATE SET n += $props, n.created_at = timestamp() "
                "ON MATCH  SET n += $props",
                {"name": name, "props": props},
            ).consume()

    def store_embedding(self, name: str, entity_type: str, embedding: list[float]):
        try:
            with self._session() as s:
                s.run(
                    f"MATCH (n:{entity_type}:Entity {{name: $name}}) "
                    "SET n.embedding = $embedding",
                    {"name": name, "embedding": embedding},
                ).consume()
        except Exception as e:
            print(f"[Neo4j] Warning — embedding skipped for '{name}': {e}")

    def create_relationship(
        self,
        source_name: str, source_type: str,
        target_name: str, target_type: str,
        rel_type: str, properties: dict = None,
    ):
        props    = properties or {}
        rel_type = rel_type.upper().replace(" ", "_").replace("-", "_")
        with self._session() as s:
            s.run(
                f"MERGE (a:{source_type}:Entity {{name: $source}}) "
                f"MERGE (b:{target_type}:Entity {{name: $target}}) "
                f"MERGE (a)-[r:{rel_type}]->(b) "
                "ON CREATE SET r += $props, r.created_at = timestamp() "
                "ON MATCH  SET r += $props",
                {"source": source_name, "target": target_name, "props": props},
            ).consume()

    # ── Reads ─────────────────────────────────────────────────────────────────

    def query(self, cypher: str, params: dict = None) -> list[dict]:
        """
        Run any Cypher query. Pass params as a plain dict — never **unpacked.
        Pinned to self.db_name so it always hits the right database.
        """
        p = params or {}
        with self._session() as s:
            return [dict(r) for r in s.run(cypher, p)]

    def vector_search(self, embedding: list[float], top_k: int = 5) -> list[dict]:
        return self.query(
            "CALL db.index.vector.queryNodes('entity_embeddings', $k, $embedding) "
            "YIELD node, score "
            "RETURN node.name AS name, "
            "[l IN labels(node) WHERE l <> 'Entity'][0] AS type, "
            "score ORDER BY score DESC",
            {"k": top_k, "embedding": embedding},
        )

    def get_stats(self) -> dict:
        node_counts = self.query(
            "MATCH (n) "
            "WITH n, [l IN labels(n) WHERE l <> 'Entity'] AS specific "
            "WHERE size(specific) > 0 "
            "RETURN specific[0] AS label, count(n) AS count "
            "ORDER BY count DESC"
        )
        rel_counts = self.query(
            "MATCH ()-[r]->() "
            "RETURN type(r) AS type, count(r) AS count "
            "ORDER BY count DESC"
        )
        return {
            "nodes":         node_counts,
            "relationships": rel_counts,
            "total_nodes":   sum(r["count"] for r in node_counts),
            "total_rels":    sum(r["count"] for r in rel_counts),
        }

    def clear_all(self):
        with self._session() as s:
            s.run("MATCH (n) DETACH DELETE n")
        print("[Neo4j] Database cleared")

    def close(self):
        self.driver.close()