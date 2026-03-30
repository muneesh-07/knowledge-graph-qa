"""
Full Ingestion Pipeline
=======================
Run this to process all documents in data/raw/markdown/ and build the Neo4j graph.

Usage:
    python scripts/ingest_pipeline.py

What it does:
    1. Loads all .txt/.md files from data/raw/markdown/
    2. Chunks each document into 800-char overlapping segments
    3. Runs entity + relationship extraction on each chunk via Ollama
    4. Resolves duplicate entity names via embedding similarity
    5. Writes everything to Neo4j Desktop (bolt://localhost:7687)
    6. Prints final graph stats — verify in Neo4j Browser

Check output in Neo4j Browser:
    MATCH (n)-[r]->(m) RETURN n, r, m LIMIT 100
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from tqdm import tqdm
from src.llm.llm_client import LLMClient
from src.ingestion.loader import DocumentLoader
from src.ingestion.chunker import DocumentChunker
from src.extraction.entity_extractor import EntityExtractor
from src.resolution.entity_resolver import EntityResolver
from src.graph.neo4j_client import Neo4jClient
from src.graph.graph_builder import GraphBuilder


def run_pipeline(data_dir: str = "data/raw/markdown", max_docs: int = None):
    print("\n" + "="*55)
    print("  Knowledge Graph Ingestion Pipeline")
    print("="*55)

    # ── Initialise all components ─────────────────────────────
    print("\n[1/6] Initialising components...")
    llm       = LLMClient()
    db        = Neo4jClient()
    chunker   = DocumentChunker(chunk_size=800, overlap=150)
    extractor = EntityExtractor(llm)
    resolver  = EntityResolver(threshold=0.88)
    builder   = GraphBuilder(db)

    # Create Neo4j indexes for fast lookups
    db.create_indexes()

    # ── Load documents ────────────────────────────────────────
    print(f"\n[2/6] Loading documents from {data_dir}...")
    loader = DocumentLoader(data_dir)
    docs   = loader.load_all()

    if max_docs:
        docs = docs[:max_docs]
        print(f"  (Limited to first {max_docs} documents)")

    if not docs:
        print("  No documents found. Run scripts/convert_to_wiki.py first.")
        return

    # ── Process each document ─────────────────────────────────
    print(f"\n[3/6] Processing {len(docs)} documents...")

    total_entities = 0
    total_rels     = 0

    for doc in tqdm(docs, desc="Ingesting"):
        # Chunk the document
        chunks = chunker.chunk(doc["text"], doc["metadata"])

        # Extract from each chunk
        chunk_results = []
        for chunk in chunks:
            result = extractor.extract(chunk)

            # Resolve entity names (deduplication)
            result = resolver.resolve(result)
            chunk_results.append(result)

        # Write to Neo4j
        stats = builder.write_batch(chunk_results, source_doc=doc["metadata"]["source"])
        total_entities += stats["entities_written"]
        total_rels     += stats["relationships_written"]

    # ── Final stats ───────────────────────────────────────────
    print("\n[4/6] Fetching graph statistics from Neo4j...")
    graph_stats = db.get_stats()

    print("\n" + "="*55)
    print("  Ingestion Complete!")
    print("="*55)
    print(f"  Documents processed : {len(docs)}")
    print(f"  Entities extracted  : {total_entities}")
    print(f"  Relationships found : {total_rels}")
    print(f"\n  Graph now contains:")
    print(f"  Total nodes         : {graph_stats['total_nodes']}")
    print(f"  Total relationships : {graph_stats['total_rels']}")
    print("\n  Node breakdown:")
    for row in graph_stats["nodes"]:
        print(f"    {row['label']:<20} {row['count']} nodes")
    print("\n  Relationship breakdown:")
    for row in graph_stats["relationships"]:
        print(f"    {row['type']:<20} {row['count']} relationships")

    print("\n" + "="*55)
    print("  Open Neo4j Browser to explore:")
    print("  http://localhost:7474")
    print("\n  Try these queries:")
    print("  MATCH (n)-[r]->(m) RETURN n, r, m LIMIT 100")
    print("  MATCH (n) RETURN labels(n)[0] AS type, count(n) AS total")
    print("="*55 + "\n")

    db.close()


if __name__ == "__main__":
    # Change max_docs to None to process all 100 documents
    run_pipeline(data_dir="data/raw/markdown", max_docs=10)
