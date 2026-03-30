# Knowledge Graph Q&A for Company Wikis

GraphRAG-powered Q&A over company documents using Neo4j + Ollama (free).

## Stack
- **LLM**: Ollama + llama3.1 (free, local) / Claude / OpenAI
- **Graph DB**: Neo4j Desktop
- **Dataset**: Re-DocRED (Hugging Face)
- **Python**: 3.12

## Quick Start

```bash
# 1. Activate virtual environment
source venv/bin/activate         # Mac/Linux
venv\Scripts\activate            # Windows

# 2. Verify everything is connected
python scripts/verify_setup.py

# 3. Download and convert Re-DocRED dataset
python scripts/download_dataset.py

# 4. Build the knowledge graph (runs on 10 docs by default)
python scripts/ingest_pipeline.py

# 5. Ask questions interactively
python scripts/query_cli.py

# 6. Start the REST API
uvicorn src.api.main:app --reload --port 8000
# Then open: http://localhost:8000/docs
```

## Before Running — Checklist

- [ ] Neo4j Desktop is open and your DBMS is **Started** (green dot)
- [ ] Ollama is running: `ollama serve`
- [ ] Virtual environment is activated: `source venv/bin/activate`
- [ ] `.env` file exists with correct Neo4j password

## Project Structure

```
knowledge-graph-qa/
├── src/
│   ├── llm/             llm_client.py       — Ollama/Claude/OpenAI wrapper
│   ├── ingestion/       loader.py           — Load .txt/.md files
│   │                    chunker.py          — Split docs into chunks
│   ├── extraction/      entity_extractor.py — LLM entity+relation extraction
│   │                    schema.py           — Pydantic models
│   ├── resolution/      entity_resolver.py  — Deduplicate entity names
│   ├── graph/           neo4j_client.py     — Neo4j operations
│   │                    graph_builder.py    — Write extractions to graph
│   ├── query/           cypher_generator.py — NL → Cypher via LLM
│   │                    query_engine.py     — GraphRAG orchestrator
│   └── api/             main.py             — FastAPI REST endpoints
├── scripts/
│   ├── verify_setup.py        — Check all connections
│   ├── download_dataset.py    — Download Re-DocRED
│   ├── ingest_pipeline.py     — Run full ingestion
│   └── query_cli.py           — Interactive terminal Q&A
├── data/
│   ├── raw/markdown/          — Input wiki documents (.txt)
│   └── ground_truth/          — Re-DocRED labels for evaluation
├── .env                       — Config (Neo4j, LLM provider)
└── requirements.txt
```

## Switching LLM Provider

In `.env`:
```
LLM_PROVIDER=ollama    # free, local
LLM_PROVIDER=claude    # paid, more accurate
LLM_PROVIDER=openai    # paid, more accurate
```

## Neo4j Browser Queries

```cypher
-- See entire graph (visual)
MATCH (n)-[r]->(m) RETURN n, r, m LIMIT 100

-- Count all nodes by type
MATCH (n) RETURN labels(n)[0] AS type, count(n) AS total ORDER BY total DESC

-- Find co-workers on a project
MATCH (p:Person)-[:WORKS_ON]->(proj:Project {name: "Project X"})
RETURN p.name

-- Multi-hop: teams affected by a service going down
MATCH (s:Service)<-[:DEPENDS_ON]-(proj:Project)<-[:WORKS_ON]-(person)-[:MEMBER_OF]->(team:Team)
WHERE s.name = "Auth Service"
RETURN DISTINCT team.name
```

## API Endpoints

| Method | Endpoint  | Description                         |
|--------|-----------|-------------------------------------|
| POST   | /query    | Ask a natural language question     |
| GET    | /stats    | Graph node + relationship counts    |
| POST   | /ingest   | Ingest a single document text       |
| GET    | /health   | Check Neo4j + API connectivity      |
| GET    | /docs     | Swagger UI                          |
