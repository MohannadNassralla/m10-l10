"""spaCy-backed entity extraction.

Used by the /extract path operation. The spaCy pipeline is constructed
once in `main.lifespan` and resolved via `Depends(get_nlp)` — do not
load the pipeline inside this module's functions.
"""
import spacy
from .models import Entity

_nlp = None

def load_nlp_pipeline():
    global _nlp
    if _nlp is None:
        _nlp = spacy.load("en_core_web_sm")
    return _nlp

def extract_entities(text: str) -> list[Entity]:
    nlp = load_nlp_pipeline()
    doc = nlp(text)
    entities = []
    for ent in doc.ents:
        entities.append(
            Entity(
                text=ent.text,
                label=ent.label_,
                start=ent.start_char,
                end=ent.end_char
            )
        )

    return sorted(entities, key=lambda x: x.start)