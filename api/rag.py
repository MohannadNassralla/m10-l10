"""RAG composer — retrieve → assemble → generate → cite → grounding check.

Per the Evaluation Methodology Rule, the grounding criterion is:
`len(citations) > 0` is required when `answer` is not the empty-
retrieval sentinel. Every cited `chunk_id` must correspond to a
chunk in the top-`k` retrieved from Weaviate.

The generator call uses `do_sample=False` so retrieval and metric
reproducibility hold across runs.
"""
import re
import numpy as np
from typing import List, Dict, Any
from .models import Citation, RAGResponse

CITATION_RE = re.compile(r"\[(\d+)\]")

def run_rag_pipeline(question: str, k: int, embedder, generator, weaviate_client) -> RAGResponse:
    # Sentinel Refusal Response
    sentinel_response = RAGResponse(
        answer="I cannot answer this from the available sources",
        citations=[],
        confidence=0.0
    )

    # 1. Retrieval
    vector = embedder.encode(question).tolist()
    
    try:
        res = (
            weaviate_client.query.get("Chunk", ["text", "chunk_id"])
            .with_near_vector({"vector": vector})
            .with_additional(["distance"])
            .with_limit(k)
            .do()
        )
        chunks = res.get("data", {}).get("Get", {}).get("Chunk", [])
    except Exception:
        chunks = []

    if not chunks:
        return sentinel_response

    # 2. Prompt Assembly
    context_str = ""
    for idx, chunk in enumerate(chunks, start=1):
        context_str += f"[{idx}] {chunk['text']}\n"

    prompt = (
        f"Background Context:\n{context_str}\n"
        f"Instructions: Answer the question based tightly on the context above. "
        f"Cite the source number in square brackets like [1] for every claim you make.\n"
        f"Question: {question}\nAnswer:"
    )

    # 3. Generation
    gen_out = generator(prompt, max_new_tokens=256, do_sample=False)
    generated_text = gen_out[0]["generated_text"]

    # 4. Citation Extraction & Grounding
    matches = CITATION_RE.findall(generated_text)
    valid_citations: List[Citation] = []
    seen_chunk_ids = set()
    scores = []

    for m in matches:
        source_idx = int(m)
    
        if 1 <= source_idx <= len(chunks):
            target_chunk = chunks[source_idx - 1]
            c_id = target_chunk["chunk_id"]
            
            if c_id not in seen_chunk_ids:
                seen_chunk_ids.add(c_id)
               
                distance = target_chunk.get("_additional", {}).get("distance", 0.0)
                score = float(np.clip(1.0 - distance, 0.0, 1.0))
                
                valid_citations.append(Citation(chunk_id=c_id, score=score))
                scores.append(score)


    if not valid_citations:
        return sentinel_response

    confidence = float(np.mean(scores)) if scores else 0.0

    return RAGResponse(
        answer=generated_text,
        citations=valid_citations,
        confidence=confidence
    )