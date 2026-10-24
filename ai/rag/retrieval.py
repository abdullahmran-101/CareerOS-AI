"""
Hybrid retrieval over DocumentChunk (README: Hybrid RAG Architecture).

Combines:
  - dense retrieval  : pgvector cosine distance on chunk.embedding
  - lexical retrieval: Postgres full-text search on chunk.content
  - metadata filter  : always scoped to a single candidate (tenant isolation)

Fused with Reciprocal Rank Fusion (RRF) rather than blending raw similarity
scores, since dense (cosine) and lexical (ts_rank) scores live on
incompatible scales — RRF only needs rank position from each list, which
sidesteps having to calibrate them against each other.

    RRF(d) = sum(1 / (k + rank_i(d)) for each retriever i where d appears)

No reranking cross-encoder yet (README lists it as part of the full
pipeline) — this module returns RRF-fused, unreranked results. Reranking is
a documented next step in ai/rag/README.md, not implemented here.
"""

from __future__ import annotations

import operator
import re
from dataclasses import dataclass
from functools import reduce

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import QuerySet

from apps.documents.models import DocumentChunk

from .embeddings_client import embed_query

RRF_K = 60  # standard smoothing constant; see module docstring formula


@dataclass
class RetrievedChunk:
    chunk_id: int
    content: str
    section: str
    metadata: dict
    document_id: int
    document_type: str
    rrf_score: float


def hybrid_retrieve(
    candidate_id: int,
    query: str,
    top_k: int = 10,
    document_types: list[str] | None = None,
) -> list[RetrievedChunk]:
    """The single entry point other modules (Evidence Engine, matching)
    should call. Always scoped to one candidate — never searches across
    candidates, which is a hard tenant-isolation requirement, not a
    performance optimization.
    """
    base_qs = DocumentChunk.objects.filter(document__owner_id=candidate_id)
    if document_types:
        base_qs = base_qs.filter(document__document_type__in=document_types)

    dense_ids = _dense_search(base_qs, query, top_k * 2)
    lexical_ids = _lexical_search(base_qs, query, top_k * 2)

    fused = _reciprocal_rank_fusion([dense_ids, lexical_ids])
    top_ids = [chunk_id for chunk_id, _ in fused[:top_k]]
    if not top_ids:
        return []

    chunks_by_id = {c.id: c for c in base_qs.select_related("document").filter(id__in=top_ids)}
    results = []
    for chunk_id, score in fused[:top_k]:
        chunk = chunks_by_id.get(chunk_id)
        if chunk is None:
            continue
        results.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                content=chunk.content,
                section=chunk.section,
                metadata=chunk.metadata,
                document_id=chunk.document_id,
                document_type=chunk.document.document_type,
                rrf_score=score,
            )
        )
    return results


def _dense_search(base_qs: QuerySet, query: str, limit: int) -> list[int]:
    query_vector = embed_query(query)
    scored = (
        base_qs.filter(embedding__isnull=False)
        .order_by(_cosine_distance_expr(query_vector))
        .values_list("id", flat=True)[:limit]
    )
    return list(scored)


def _cosine_distance_expr(query_vector: list[float]):
    from pgvector.django import CosineDistance

    return CosineDistance("embedding", query_vector)


def _lexical_search(base_qs: QuerySet, query: str, limit: int) -> list[int]:
    # Terms are OR-ed: plainto_tsquery would AND every word, which almost never
    # matches a multi-term query like "kubernetes k8s kubectl helm".
    # SearchVector is computed inline (fine at this data volume); the scale-up
    # path is a stored, GIN-indexed tsvector column.
    tokens = [t for t in re.findall(r"[A-Za-z0-9+#.]+", query) if len(t) > 1]
    if not tokens:
        return []
    search_query = reduce(operator.or_, (SearchQuery(t) for t in tokens))
    vector = SearchVector("content")
    scored = (
        base_qs.annotate(rank=SearchRank(vector, search_query))
        .filter(rank__gt=0)
        .order_by("-rank")
        .values_list("id", flat=True)[:limit]
    )
    return list(scored)


def _reciprocal_rank_fusion(ranked_lists: list[list[int]]) -> list[tuple[int, float]]:
    scores: dict[int, float] = {}
    for ranked_list in ranked_lists:
        for rank, doc_id in enumerate(ranked_list):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (RRF_K + rank + 1)
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)
