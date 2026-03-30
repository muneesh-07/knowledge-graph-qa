"""
Interactive Query CLI — with vector fallback display.

Changes from original:
- Initialises shared embedder and passes it to QueryEngine
- Shows retrieval path (graph vs vector) for each answer
- Shows vector similarity scores when fallback is used
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sentence_transformers import SentenceTransformer
from src.llm.llm_client import LLMClient
from src.graph.neo4j_client import Neo4jClient
from src.query.cypher_generator import CypherGenerator
from src.query.query_engine import QueryEngine


def main():
    print("\n" + "="*55)
    print("  Knowledge Graph Q&A — Interactive CLI")
    print("="*55)
    print("  Initialising...")

    embedder   = SentenceTransformer("all-MiniLM-L6-v2")
    llm        = LLMClient()
    db         = Neo4jClient()
    cypher_gen = CypherGenerator(llm)
    engine     = QueryEngine(db, cypher_gen, llm, embedder=embedder)

    stats = db.get_stats()
    print(f"\n  Graph: {stats['total_nodes']} nodes, {stats['total_rels']} relationships")
    print("  Type 'quit' to exit | 'stats' for node counts\n")

    while True:
        try:
            question = input("❓ Your question: ").strip()
        except (KeyboardInterrupt, EOFError):
            break

        if not question:
            continue
        if question.lower() in ("quit", "exit", "q"):
            break
        if question.lower() == "stats":
            s = db.get_stats()
            print(f"\n  Nodes: {s['total_nodes']}  |  Relationships: {s['total_rels']}")
            for row in s["nodes"]:
                if row["label"]:
                    print(f"    {row['label']:<20} {row['count']}")
            print()
            continue

        print("  Thinking...", end="", flush=True)
        result = engine.answer(question)
        print("\r" + " " * 15 + "\r", end="")

        # ── Display answer ─────────────────────────────────────────────
        path_label = (
            "📊 graph traversal"
            if result.get("retrieval_path") == "graph"
            else "🔍 vector similarity search"
        )
        print(f"\n  [{path_label}]")
        print(f"\n  Answer:\n  {result['answer']}")

        if result.get("cypher"):
            print(f"\n  Cypher:\n  {result['cypher']}")

        if result.get("raw_results"):
            print(f"\n  Results ({len(result['raw_results'])} rows):")
            for row in result["raw_results"][:5]:
                print(f"    {row}")

        if result.get("error"):
            print(f"\n  ⚠️  Error: {result['error']}")

        print()

    db.close()
    print("\nGoodbye!\n")


if __name__ == "__main__":
    main()
