"""
Neo4j client — connects to your Neo4j Desktop instance.
Handles creating nodes, relationships, and running Cypher queries.

All writes use MERGE so re-running the pipeline never creates duplicates.
Every relationship stores its source document for full traceability.
"""

import os
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()


class Neo4jClient:
    """
    Wraps the official Neo4j Python driver.

    Connects to Neo4j Desktop via bolt://localhost:7687.
    Make sure your DBMS is Started in Neo4j Desktop before running.

    Usage:
        db = Neo4jClient()
        db.create_entity("Alice", "Person", {"role": "Engineer"})
        db.create_relationship("Alice", "Person", "Project X", "Project", "WORKS_ON")
        results = db.query("MATCH (n:Person) RETURN n.name LIMIT 5")
    """

    def __init__(self):
        uri      = os.getenv("NEO4J_URI",     "bolt://localhost:7687")
        user     = os.getenv("NEO4J_USER",    "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "KGpassword123")

        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.driver.verify_connectivity()
        print(f"[Neo4j] Connected at {uri}")

    # ── Schema Setup ──────────────────────────────────────────────────────────

    def create_indexes(self):
        """
        Create indexes for fast lookup by entity name.
        Run once at the start of ingestion.
        """
        index_queries = [
            "CREATE INDEX person_name IF NOT EXISTS FOR (n:Person)   ON (n.name)",
            "CREATE INDEX team_name   IF NOT EXISTS FOR (n:Team)     ON (n.name)",
            "CREATE INDEX project_name IF NOT EXISTS FOR (n:Project) ON (n.name)",
            "CREATE INDEX service_name IF NOT EXISTS FOR (n:Service) ON (n.name)",
            "CREATE INDEX tech_name   IF NOT EXISTS FOR (n:Technology) ON (n.name)",
        ]
        with self.driver.session() as session:
            for q in index_queries:
                session.run(q)
        print("[Neo4j] Indexes created")

    # ── Write Operations ──────────────────────────────────────────────────────

    def create_entity(self, name: str, entity_type: str, properties: dict = None):
        """
        Create or update a node. MERGE means no duplicates on re-run.
        """
        props = properties or {}
        query = f"""
            MERGE (n:{entity_type} {{name: $name}})
            ON CREATE SET n += $props, n.created_at = timestamp()
            ON MATCH  SET n += $props
            RETURN n
        """
        with self.driver.session() as session:
            session.run(query, name=name, props=props)

    def create_relationship(
        self,
        source_name:  str,
        source_type:  str,
        target_name:  str,
        target_type:  str,
        rel_type:     str,
        properties:   dict = None,
    ):
        """
        Create or update a relationship between two nodes.
        Both nodes are MERGEd so they're created if they don't exist yet.
        """
        props = properties or {}
        query = f"""
            MERGE (a:{source_type} {{name: $source}})
            MERGE (b:{target_type} {{name: $target}})
            MERGE (a)-[r:{rel_type}]->(b)
            ON CREATE SET r += $props, r.created_at = timestamp()
            ON MATCH  SET r += $props
            RETURN r
        """
        with self.driver.session() as session:
            session.run(query, source=source_name, target=target_name, props=props)

    # ── Read Operations ───────────────────────────────────────────────────────

    def query(self, cypher: str, params: dict = None) -> list[dict]:
        """
        Run any Cypher query and return results as a list of dicts.
        """
        params = params or {}
        with self.driver.session() as session:
            result = session.run(cypher, **params)
            return [dict(record) for record in result]

    def get_stats(self) -> dict:
        """
        Return node and relationship counts — useful for monitoring ingestion.
        Visible in Neo4j Browser as:  MATCH (n) RETURN labels(n)[0], count(n)
        """
        node_counts = self.query("""
            MATCH (n)
            RETURN labels(n)[0] AS label, count(n) AS count
            ORDER BY count DESC
        """)
        rel_counts = self.query("""
            MATCH ()-[r]->()
            RETURN type(r) AS type, count(r) AS count
            ORDER BY count DESC
        """)
        return {
            "nodes":         node_counts,
            "relationships": rel_counts,
            "total_nodes":   sum(r["count"] for r in node_counts),
            "total_rels":    sum(r["count"] for r in rel_counts),
        }

    def clear_all(self):
        """
        ⚠️  Delete everything in the database. Use only during development.
        """
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
        print("[Neo4j] Database cleared")

    def close(self):
        self.driver.close()
