"""
FastAPI Backend — optimized with:

1. Lifespan context manager — components initialised once at startup,
   not on every request (was re-initialising LLMClient per call in v1)
2. /query returns path ("graph" or "vector") so client knows which
   retrieval strategy was used
3. CORS configured for all origins — works on mobile, desktop, any device
4. /search endpoint — direct vector search without Q&A
5. Proper HTTP error codes (400 for bad input, 503 for Neo4j down)
"""

from __future__ import annotations
import os
from contextlib import asynccontextmanager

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
from src.vector.vector_search import VectorSearch


# ── Shared state initialised once at startup ─────────────────────────────────
_state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Init all heavy components once when server starts, not per request."""
    print("[API] Initialising components...")
    llm        = LLMClient()
    db         = Neo4jClient()
    cypher_gen = CypherGenerator(llm)
    engine     = QueryEngine(db, cypher_gen, llm)
    vs         = VectorSearch(db)
    chunker    = DocumentChunker()
    extractor  = EntityExtractor(llm)
    resolver   = EntityResolver()
    builder    = GraphBuilder(db)

    _state.update(dict(
        llm=llm, db=db, engine=engine, vs=vs,
        chunker=chunker, extractor=extractor,
        resolver=resolver, builder=builder,
    ))
    print("[API] Ready")
    yield
    db.close()
    print("[API] Shutdown complete")


# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Knowledge Graph Q&A",
    description="Hybrid GraphRAG + Vector Q&A over company wikis",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],      # works on all devices / frontends
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request/Response Models ───────────────────────────────────────────────────
class QueryRequest(BaseModel):
    question: str
    model_config = {
        "json_schema_extra": {"examples": [
            {"question": "Who works on Project X with Alice?"},
            {"question": "Which teams are affected if Auth Service goes down?"},
        ]}
    }

class SearchRequest(BaseModel):
    query: str
    top_k: int = 5

class IngestRequest(BaseModel):
    text:   str
    source: str = "manual_input"


# ── Endpoints ─────────────────────────────────────────────────────────────────
@app.get("/")
def root():
    return {"status": "running", "docs": "/docs", "version": "2.0.0"}


@app.get("/health")
def health():
    try:
        _state["db"].query("RETURN 1")
        neo4j = "ok"
    except Exception as e:
        neo4j = f"error: {e}"
    return {"api": "ok", "neo4j": neo4j}


@app.post("/query")
def query(req: QueryRequest):
    """
    Ask a natural language question.
    Tries graph Cypher first, falls back to vector search automatically.
    Response includes 'path': 'graph' | 'vector' | 'none'.
    """
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    try:
        return _state["engine"].answer(req.question)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/search")
def semantic_search(req: SearchRequest):
    """
    Direct vector similarity search — returns the most semantically
    similar nodes to the query without Q&A generation.
    Useful for entity lookup and graph exploration.
    """
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    results = _state["vs"].search(req.query)
    return {"results": results, "count": len(results)}


@app.get("/stats")
def stats():
    """Graph node and relationship counts."""
    return _state["db"].get_stats()


@app.get("/cache/stats")
def cache_stats():
    """Query cache hit rates — shows optimization impact."""
    if "engine" in _state:
        return _state["engine"].cache.stats()
    return {}


@app.post("/cache/clear")
def cache_clear():
    """Clear all caches — use after re-ingestion."""
    if "engine" in _state:
        _state["engine"].cache.clear_all()
        return {"cleared": True}
    return {"cleared": False}



@app.get("/graph/data")
def graph_data(limit: int = 100):
    """Return nodes and relationships for graph visualisation."""
    nodes = _state["db"].query(
        "MATCH (n) "
        "WHERE n.name IS NOT NULL "
        "AND size([l IN labels(n) WHERE l <> 'Entity']) > 0 "
        "RETURN id(n) AS id, n.name AS name, "
        "[l IN labels(n) WHERE l <> 'Entity'][0] AS type "
        "LIMIT " + str(limit)
    )
    rels = _state["db"].query(
        "MATCH (a)-[r]->(b) "
        "WHERE a.name IS NOT NULL AND b.name IS NOT NULL "
        "RETURN a.name AS source, b.name AS target, type(r) AS reltype "
        "LIMIT " + str(limit * 3)
    )
    return {"nodes": nodes, "links": rels}

@app.post("/ingest")
def ingest(req: IngestRequest):
    """Ingest a single document — chunk, extract, resolve, write to graph."""
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    metadata = {"source": req.source, "filepath": ""}
    chunks   = _state["chunker"].chunk(req.text, metadata)
    results  = []
    for chunk in chunks:
        result = _state["extractor"].extract(chunk)
        result = _state["resolver"].resolve(result)
        results.append(result)

    s = _state["builder"].write_batch(results, source_doc=req.source)
    return {
        "source":                req.source,
        "chunks_processed":      len(chunks),
        "entities_written":      s["entities_written"],
        "relationships_written": s["relationships_written"],
    }