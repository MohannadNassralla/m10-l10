"""Pydantic request/response models for the recipe service.

These are the typed-boundary contracts. They must mirror the TypeScript
interfaces in `web/lib/types.ts` exactly — drift produces silent render
failures in the Next.js frontend.
"""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field, ConfigDict

# --- Task 1: NLP /extract Shapes ---
class ExtractRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)

class Entity(BaseModel):
    text: str
    label: str
    start: int
    end: int

class ExtractResponse(BaseModel):
    entities: List[Entity]

# --- Task 2: KG /kg/query Shapes ---
class KGRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)

class KGResponse(BaseModel):
    cypher: str
    rows: List[Dict[str, Any]]
    count: int

class UnsupportedQueryDetail(BaseModel):
    reason: str = "unsupported_question"
    supported_patterns: List[str]

# --- Task 3: RAG /rag/answer Shapes ---
class RAGRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    k: int = Field(4, ge=1, le=10)

class Citation(BaseModel):
    chunk_id: int
    score: float

class RAGResponse(BaseModel):
    answer: str
    citations: List[Citation]
    confidence: float

# --- Task 5: Health & Readiness Shapes ---
class HealthResponse(BaseModel):
    status: str

class ReadyDetail(BaseModel):
    neo4j: str
    weaviate: str