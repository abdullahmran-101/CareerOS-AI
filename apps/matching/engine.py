"""
Readiness scoring (README: Candidate <-> Job Matching, "Why am I not 90%?").

    readiness = 100 * sum(weight_i * score_i) / sum(weight_i)

weight_i: requirement importance (high=3, medium=2, low=1).
score_i : evidence-based, from apps.evidence.engine.assess_skill (1.0 / 0.7 /
          0.35 / 0.0). A skill that is merely CLAIMED earns partial credit; one
          corroborated by independent sources earns full credit.

compute_readiness() is a pure function (no DB), so the maths is unit-tested
independently of retrieval.
"""

from __future__ import annotations

from apps.documents.models import Document
from apps.evidence.engine import assess_skill
from apps.profiles.models import CandidateProfile

IMPORTANCE_WEIGHT = {"high": 3, "medium": 2, "low": 1}
TARGET_READINESS = 90.0


def assess_requirements(user_id: int, job) -> list[dict]:
    items = []
    for req in job.requirements.select_related("skill"):
        a = assess_skill(user_id, req.skill.name)
        items.append({
            "skill": req.skill.name,
            "importance": req.importance,
            "weight": IMPORTANCE_WEIGHT.get(req.importance, 2),
            "score": a.score,
            "strength": a.strength,
            "level": a.level,
            "independent_sources": a.independent_sources,
            "resume_mentions": a.resume_mentions,
            "evidence": a.evidence_snippets,
        })
    return items


def _reason(item: dict) -> str:
    level, n = item["level"], item["independent_sources"]
    if level == "missing":
        return "No evidence in your CV or connected sources."
    if level == "claimed_only":
        return "Mentioned in your CV, but no independent evidence (GitHub, certificates, project docs)."
    if n == 1:
        return "Supported by 1 independent source; a second would make this strong."
    return f"Supported by {n} independent sources."


def compute_readiness(items: list[dict], target: float = TARGET_READINESS) -> dict:
    total_weight = sum(i["weight"] for i in items)
    if not total_weight:
        return {"readiness": 0.0, "strengths": [], "gaps": [], "path_to_target": [],
                "points_to_target": round(target, 1), "breakdown": []}

    readiness = round(100.0 * sum(i["weight"] * i["score"] for i in items) / total_weight, 1)
    enriched = []
    for i in items:
        points = round(100.0 * i["weight"] * (1 - i["score"]) / total_weight, 1)
        enriched.append({**i, "points_available": points, "reason": _reason(i)})

    strengths = sorted((e for e in enriched if e["score"] >= 0.7), key=lambda e: -e["weight"] * e["score"])
    gaps = sorted((e for e in enriched if e["score"] < 0.7), key=lambda e: -e["points_available"])

    need = max(0.0, target - readiness)
    path, gained = [], 0.0
    for e in sorted((e for e in enriched if e["points_available"] > 0), key=lambda e: -e["points_available"]):
        if gained >= need:
            break
        path.append({"skill": e["skill"], "points_available": e["points_available"], "reason": e["reason"]})
        gained += e["points_available"]

    return {"readiness": readiness, "strengths": strengths, "gaps": gaps, "path_to_target": path,
            "points_to_target": round(need, 1), "breakdown": enriched}


def summarize_profile(user_id: int) -> dict:
    profile = CandidateProfile.objects.filter(user_id=user_id).first()
    base = {"name": "", "title": "", "projects": [], "experience_count": 0, "claims_count": 0,
            "repositories": [], "documents_count": Document.objects.filter(owner_id=user_id).count()}
    if profile is None:
        return base
    base.update({
        "name": profile.full_name,
        "title": profile.professional_title,
        "projects": [p.name for p in profile.projects.all()[:10]],
        "experience_count": profile.experience.count(),
        "claims_count": profile.skill_claims.count(),
        "repositories": [r.full_name for r in profile.repositories.all()[:10]],
    })
    return base
