"""
Full Ingestion Pipeline — with vector embeddings and doc filtering.

Run:
    python scripts/ingest_pipeline.py
"""

import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from tqdm import tqdm
from sentence_transformers import SentenceTransformer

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

    # ── Load embedding model ONCE ──────────────────────────────────────────
    print("\n[1/6] Loading embedding model (all-MiniLM-L6-v2)...")
    embedder = SentenceTransformer("all-MiniLM-L6-v2")
    print("  Model ready (384-dim, cosine similarity)")

    # ── Initialise components ──────────────────────────────────────────────
    print("\n[2/6] Initialising components...")
    llm       = LLMClient()
    db        = Neo4jClient()
    chunker   = DocumentChunker(chunk_size=800, overlap=150)
    extractor = EntityExtractor(llm)
    resolver  = EntityResolver(threshold=0.88)
    builder   = GraphBuilder(db, embedder=embedder)

    db.create_indexes()
    db.create_vector_index(dimensions=384)

    # ── Load documents — filter to only docs with people / orgs ───────────
    print(f"\n[3/6] Loading documents from {data_dir}...")
    all_docs = DocumentLoader(data_dir).load_all()

    gt_path = "data/ground_truth/train_ground_truth.json"
    if os.path.exists(gt_path):
        with open(gt_path) as f:
            gt = json.load(f)
        useful = []
        for i, doc in enumerate(all_docs):
            if i >= len(gt):
                break
            entities   = gt[i].get("ground_truth_entities", [])
            has_people = any(e["type"] == "PER" for e in entities)
            has_orgs   = any(e["type"] == "ORG" for e in entities)
            if has_people or has_orgs:
                useful.append(doc)
        print(f"  Filtered: {len(useful)} docs with people/orgs (from {len(all_docs)} total)")
        docs = useful
    else:
        docs = all_docs
        print(f"  Loaded {len(docs)} documents (no ground truth filter)")

    if max_docs:
        docs = docs[:max_docs]
        print(f"  (Capped at first {max_docs} documents)")

    if not docs:
        print("  No documents found. Run scripts/download_dataset.py first.")
        return

    # ── Process each document ──────────────────────────────────────────────
    print(f"\n[4/6] Processing {len(docs)} documents...")
    total_e = total_r = 0

    for doc in tqdm(docs, desc="Ingesting"):
        chunks  = chunker.chunk(doc["text"], doc["metadata"])
        results = []
        for chunk in chunks:
            result = extractor.extract(chunk)
            result = resolver.resolve(result)
            results.append(result)

        stats    = builder.write_batch(results, source_doc=doc["metadata"]["source"])
        total_e += stats["entities_written"]
        total_r += stats["relationships_written"]

    # ── Final stats ────────────────────────────────────────────────────────
    print("\n[5/6] Fetching graph statistics...")
    graph_stats = db.get_stats()

    print("\n" + "="*55)
    print("  Ingestion Complete!")
    print("="*55)
    print(f"  Documents processed : {len(docs)}")
    print(f"  Entities extracted  : {total_e}")
    print(f"  Relationships found : {total_r}")
    print(f"\n  Graph:")
    print(f"  Total nodes         : {graph_stats['total_nodes']}")
    print(f"  Total relationships : {graph_stats['total_rels']}")
    print("\n  Node breakdown:")
    for row in graph_stats["nodes"]:
        if row["label"]:
            print(f"    {row['label']:<20} {row['count']} nodes")
    print("\n  Relationship breakdown:")
    for row in graph_stats["relationships"]:
        print(f"    {row['type']:<20} {row['count']} relationships")
    print("\n  Open Neo4j Browser: http://localhost:7474")
    print("  MATCH (n)-[r]->(m) RETURN n, r, m LIMIT 100")
    print("="*55 + "\n")

    db.close()


if __name__ == "__main__":
    run_pipeline(data_dir="data/raw/markdown", max_docs=10)