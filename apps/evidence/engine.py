"""
Evidence Engine (README: Evidence Engine, the core differentiator).

assess_skill() answers: "how well is this skill substantiated by the candidate's
connected sources?" It uses Hybrid RAG to surface candidate chunks, then applies
a deterministic RELEVANCE GATE: a chunk only counts as evidence if it actually
mentions the skill (or a known alias). Without that gate, dense retrieval would
always return the nearest chunks even when nothing is relevant, and every skill
would look "supported".

Strength rules (inspectable, not a learned score):
  - 2+ independent sources mention it  -> high   (score 1.0)
  - 1 independent source               -> medium (score 0.7)
  - only the CV mentions it            -> low    (score 0.35, "claimed only")
  - nothing mentions it                -> none   (score 0.0, "missing")
"Independent" = any document that is not a resume (GitHub repo, certificate,
project doc). This is not a judgment of honesty: absence of evidence in
connected sources is reported as weak evidence, not as a false claim.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.db import transaction

from ai.rag.retrieval import RetrievedChunk, hybrid_retrieve
from apps.profiles.models import SkillClaim
from apps.profiles.skills import search_terms_for, text_mentions_skill

from .models import Evidence

SCORE_BY_STRENGTH = {"high": 1.0, "medium": 0.7, "low": 0.35, "none": 0.0}


@dataclass
class SkillAssessment:
    skill: str
    strength: str
    score: float
    level: str  # verified | claimed_only | missing
    independent_sources: int
    resume_mentions: int
    evidence_snippets: list = field(default_factory=list)
    independent_chunks: list = field(default_factory=list)


def _snippet(r: RetrievedChunk) -> dict:
    return {
        "source": r.metadata.get("source") or r.document_type,
        "document_type": r.document_type,
        "section": r.section,
        "text": r.content[:240],
    }


def assess_skill(user_id: int, skill_name: str) -> SkillAssessment:
    query = " ".join(search_terms_for(skill_name))
    results = hybrid_retrieve(candidate_id=user_id, query=query, top_k=25)
    matched = [r for r in results if text_mentions_skill(r.content, skill_name)]
    independent = [r for r in matched if r.document_type != "resume"]
    resume_hits = [r for r in matched if r.document_type == "resume"]
    independent_sources = len({r.document_id for r in independent})

    if independent_sources >= 2:
        strength = "high"
    elif independent_sources == 1:
        strength = "medium"
    elif resume_hits:
        strength = "low"
    else:
        strength = "none"

    level = {"high": "verified", "medium": "verified", "low": "claimed_only", "none": "missing"}[strength]
    snippets_source = independent or resume_hits
    return SkillAssessment(
        skill=skill_name,
        strength=strength,
        score=SCORE_BY_STRENGTH[strength],
        level=level,
        independent_sources=independent_sources,
        resume_mentions=len(resume_hits),
        evidence_snippets=[_snippet(r) for r in snippets_source[:3]],
        independent_chunks=independent,
    )


@transaction.atomic
def verify_skill_claim(skill_claim: SkillClaim) -> str:
    """Assess one CV claim, persist the supporting Evidence rows (idempotent),
    and update the claim's evidence_strength. A claim whose skill is not found
    anywhere is stored as 'low' (claimed, unsupported), never as 'false'.
    """
    assessment = assess_skill(skill_claim.profile.user_id, skill_claim.skill.name)
    Evidence.objects.filter(skill_claim=skill_claim).delete()
    Evidence.objects.bulk_create(
        [
            Evidence(skill_claim=skill_claim, chunk_id=r.chunk_id, relevance_score=r.rrf_score)
            for r in assessment.independent_chunks
        ]
    )
    strength = assessment.strength if assessment.strength != "none" else "low"
    skill_claim.evidence_strength = strength
    skill_claim.save(update_fields=["evidence_strength"])
    return strength


def verify_all_claims_for_profile(profile_id: int) -> dict:
    summary = {"total": 0, "high": 0, "medium": 0, "low": 0}
    for claim in SkillClaim.objects.filter(profile_id=profile_id).select_related("skill", "profile"):
        strength = verify_skill_claim(claim)
        summary["total"] += 1
        summary[strength] += 1
    return summary
