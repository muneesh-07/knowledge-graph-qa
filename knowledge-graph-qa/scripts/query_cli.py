"""
Interactive Query CLI
=====================
Test the knowledge graph Q&A from your terminal without starting the API.

    python scripts/query_cli.py

Type questions like:
    > Who works on Project X?
    > Which teams are affected if the Auth Service goes down?
    > What technologies does Project Atlas use?
    > quit
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.llm.llm_client import LLMClient
from src.graph.neo4j_client import Neo4jClient
from src.query.cypher_generator import CypherGenerator
from src.query.query_engine import QueryEngine


def main():
    print("\n" + "="*55)
    print("  Knowledge Graph Q&A — Interactive CLI")
    print("="*55)
    print("  Initialising...\n")

    llm        = LLMClient()
    db         = Neo4jClient()
    cypher_gen = CypherGenerator(llm)
    engine     = QueryEngine(db, cypher_gen, llm)

    # Quick graph stats
    stats = db.get_stats()
    print(f"  Graph: {stats['total_nodes']} nodes, {stats['total_rels']} relationships")
    print("  Type 'quit' to exit, 'stats' to see graph counts\n")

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
            stats = db.get_stats()
            print(f"\n  Nodes: {stats['total_nodes']}  |  Relationships: {stats['total_rels']}")
            for row in stats["nodes"]:
                print(f"    {row['label']:<20} {row['count']}")
            print()
            continue

        print("\n  Thinking...", end="", flush=True)
        result = engine.answer(question)
        print("\r" + " " * 15 + "\r", end="")

        print(f"\n  Answer:\n  {result['answer']}")

        if result.get("cypher"):
            print(f"\n  Cypher used:\n  {result['cypher']}")

        if result.get("raw_results"):
            print(f"\n  Raw results ({len(result['raw_results'])} rows):")
            for row in result["raw_results"][:5]:
                print(f"    {row}")

        print()

    db.close()
    print("\nGoodbye!\n")


if __name__ == "__main__":
    main()
