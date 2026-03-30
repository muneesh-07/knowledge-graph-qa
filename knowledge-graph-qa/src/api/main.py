"""
FastAPI Backend
===============
Exposes the knowledge graph Q&A as a REST API.

Endpoints:
    POST /query   — ask a natural language question
    GET  /stats   — graph node/relationship counts
    POST /ingest  — trigger ingestion of a single document text

Run:
    uvicorn src.api.main:app --reload --port 8000

Then open: http://localhost:8000/docs  (Swagger UI)
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from src.llm.llm_client import LLMClient
from src.graph.neo4j_client import Neo4jClient
from src.query.cypher_generator import CypherGenerator
from src.query.query_engine import QueryEngine
from src.ingestion.chunker import DocumentChunker
from src.extraction.entity_extractor import EntityExtractor
from src.resolution.entity_resolver import EntityResolver
from src.graph.graph_builder import GraphBuilder


# ── App Setup ─────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Knowledge Graph Q&A",
    description="GraphRAG-powered Q&A over company wikis using Neo4j + Ollama",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Shared components (initialised once at startup) ───────────────────────────

llm        = LLMClient()
db         = Neo4jClient()
cypher_gen = CypherGenerator(llm)
engine     = QueryEngine(db, cypher_gen, llm)

chunker   = DocumentChunker()
extractor = EntityExtractor(llm)
resolver  = EntityResolver()
builder   = GraphBuilder(db)


# ── Request / Response Models ─────────────────────────────────────────────────

class QueryRequest(BaseModel):
    question: str

    model_config = {
        "json_schema_extra": {
            "examples": [
                {"question": "Who works on Project X with Alice?"},
                {"question": "Which teams own services that Project Atlas depends on?"},
            ]
        }
    }

class IngestRequest(BaseModel):
    text:   str
    source: str = "manual_input"


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {
        "status":  "running",
        "message": "Knowledge Graph Q&A API — visit /docs for Swagger UI",
    }


@app.get("/health")
def health():
    try:
        db.query("RETURN 1")
        neo4j_ok = True
    except Exception:
        neo4j_ok = False

    return {
        "api":   "ok",
        "neo4j": "ok" if neo4j_ok else "unreachable — start DBMS in Neo4j Desktop",
    }


@app.post("/query")
def query(req: QueryRequest):
    """
    Ask a natural language question about people, projects, teams, and services.

    The engine:
    1. Converts the question to Cypher via LLM
    2. Runs Cypher against Neo4j
    3. Returns a natural language answer + the raw graph results
    """
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    result = engine.answer(req.question)
    return result


@app.get("/stats")
def stats():
    """
    Returns node and relationship counts from the knowledge graph.
    Check this after ingestion to verify data was written correctly.
    """
    return db.get_stats()


@app.post("/ingest")
def ingest(req: IngestRequest):
    """
    Ingest a single document — chunk it, extract entities, write to graph.
    Useful for testing individual documents before running the full pipeline.
    """
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    metadata = {"source": req.source, "filepath": ""}
    chunks   = chunker.chunk(req.text, metadata)
    results  = []

    for chunk in chunks:
        result  = extractor.extract(chunk)
        result  = resolver.resolve(result)
        results.append(result)

    stats = builder.write_batch(results, source_doc=req.source)

    return {
        "source":                req.source,
        "chunks_processed":      len(chunks),
        "entities_written":      stats["entities_written"],
        "relationships_written": stats["relationships_written"],
    }
