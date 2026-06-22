"""Wraps the vendored W9B deterministic NL→Cypher mapper.

The mapper itself is vendored under `w9b_mapper/` and must not be
modified. This module provides the thin function the path operation
calls.
"""
from neo4j import Session
from fastapi import HTTPException
from .w9b_mapper import deterministic_mapper, UnsupportedQueryError

def query_knowledge_graph(session: Session, question: str) -> dict:
    try:
       
        cypher_query = deterministic_mapper(question)
    
        result = session.run(cypher_query)
        rows = [record.data() for record in result]
        
        return {
            "cypher": cypher_query,
            "rows": rows,
            "count": len(rows)
        }
    except UnsupportedQueryError as e:
      
        raise HTTPException(
            status_code=422,
            detail={
                "reason": "unsupported_question",
                "supported_patterns": getattr(e, "supported_patterns", [])
            }
        )