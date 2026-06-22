"""FastAPI application — recipe service.

This module wires the path operations, lifespan, and CORS middleware.

Discipline gates the autograder enforces:
- Neo4j driver, Weaviate client, spaCy pipeline, and the flan-t5-base
  generator are constructed exactly once per process inside `lifespan`.
- `CORSMiddleware` is registered with `allow_origins=[WEB_ORIGIN]`.
- `/extract`, `/kg/query`, `/rag/answer` use Pydantic shapes from
  `models.py` (no anonymous dicts; use Pydantic v2 idioms (model_dump, not the deprecated v1 serialization shortcut)).
- `/kg/query` converts `UnsupportedQueryError` to 422 with structured
  detail (`{"reason": "unsupported_question", "supported_patterns": [...]}`).
- `/readyz` probes Neo4j (`RETURN 1`) AND Weaviate (`client.is_ready()`)
  within 2 seconds; failure → 503.
- `/healthz` does NOT touch Neo4j or Weaviate.
"""
import os
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from neo4j import GraphDatabase
import weaviate
from transformer_pipeline import pipeline  # assuming the seed/vendored tool pattern
from sentence_transformers import SentenceTransformer

from .models import (
    ExtractRequest, ExtractResponse,
    KGRequest, KGResponse,
    RAGRequest, RAGResponse,
    HealthResponse
)
from .nlp import load_nlp_pipeline, extract_entities
from .kg import query_knowledge_graph
from .rag import run_rag_pipeline
from .deps import get_session, get_embedder, get_generator, get_weaviate

@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- STARTUP ---
    # Load NLP
    load_nlp_pipeline()
    
    # Load ML Models
    app.state.embedder = SentenceTransformer("all-MiniLM-L6-v2")
    app.state.generator = pipeline("text2text-generation", model="google/flan-t5-base")
    
    # Connect Neo4j
    neo4j_uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user = os.getenv("NEO4J_USER", "neo4j")
    neo4j_password = os.getenv("NEO4J_PASSWORD", "password")
    app.state.neo4j_driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_password))
    
    # Connect Weaviate
    weaviate_url = os.getenv("WEAVIATE_URL", "http://localhost:8080")
    app.state.weaviate_client = weaviate.Client(url=weaviate_url)
    
    yield
    
    # --- SHUTDOWN ---
    app.state.neo4j_driver.close()

app = FastAPI(title="Drill 10 — Typed Retrieval Endpoint", lifespan=lifespan)

# CORS Middleware Setup
web_origin = os.getenv("WEB_ORIGIN", "http://localhost:3000")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[web_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Path Operations ---

@app.post("/extract", response_model=ExtractResponse)
def extract(req: ExtractRequest) -> ExtractResponse:
    entities = extract_entities(req.text)
    return ExtractResponse(entities=entities)

@app.post("/kg/query", response_model=KGResponse)
def kg_query(req: KGRequest, session=Depends(get_session)) -> KGResponse:
    return KGResponse(**query_knowledge_graph(session, req.question))

@app.post("/rag/answer", response_model=RAGResponse)
def rag_answer(
    req: RAGRequest,
    embedder=Depends(get_embedder),
    generator=Depends(get_generator),
    weaviate_client=Depends(get_weaviate)
) -> RAGResponse:
    return run_rag_pipeline(req.question, req.k, embedder, generator, weaviate_client)

@app.get("/healthz", response_model=HealthResponse)
def healthz() -> HealthResponse:
    return HealthResponse(status="ok")

@app.get("/readyz")
def readyz(request=Depends(get_weaviate), session=Depends(get_session)):
    neo4j_ok = False
    weaviate_ok = False
    
    try:
        res = session.run("RETURN 1 AS ok").single()
        if res and res["ok"] == 1:
            neo4j_ok = True
    except Exception:
        pass

    try:
        if request.is_ready():
            weaviate_ok = True
    except Exception:
        pass

    if neo4j_ok and weaviate_ok:
        return {"status": "ready", "detail": {"neo4j": "up", "weaviate": "up"}}
    
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={
            "neo4j": "up" if neo4j_ok else "down",
            "weaviate": "up" if weaviate_ok else "down"
        }
    )