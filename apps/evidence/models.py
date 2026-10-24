from django.db import models

from apps.documents.models import DocumentChunk
from apps.profiles.models import SkillClaim


class Evidence(models.Model):
    """One retrieved chunk that corroborates (or fails to corroborate) a
    SkillClaim (README: Evidence Engine module). A SkillClaim can have
    multiple Evidence rows — the engine records every relevant chunk it
    found, not just the best one, so a human can inspect what the strength
    label was actually based on (README: Hallucination Control ->
    "every claim assessment... is tagged with the source chunk(s) it was
    based on").
    """

    skill_claim = models.ForeignKey(SkillClaim, on_delete=models.CASCADE, related_name="evidence_items")
    chunk = models.ForeignKey(DocumentChunk, on_delete=models.CASCADE, related_name="evidence_items")
    relevance_score = models.FloatField(help_text="RRF fusion score from Hybrid RAG retrieval, for ranking/debugging.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("skill_claim", "chunk")
        ordering = ["-relevance_score"]
