"""Separated from ai/embeddings/service.py to keep ai/rag's imports pointed
at one small, stable surface (`embed_query`) rather than the whole embedding
service module — makes it obvious this is the only embedding call retrieval
code is allowed to make.
"""

from ai.embeddings.service import embed_text


def embed_query(query: str) -> list[float]:
    return embed_text(query)
