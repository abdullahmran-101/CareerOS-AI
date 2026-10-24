"""
The async pipeline described in the README's End-to-End Data Flow and
Background Processing sections, minus embedding/vector storage (that lands
with the RAG module). Current scope:

    upload -> parse (text extraction) -> chunk -> LLM extract -> populate profile

Idempotent by design: re-running this task for the same document_id is safe
because it re-derives state from the document rather than appending to it
(profile child records are cleared and rewritten for this document's data).
"""

from __future__ import annotations

import logging

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from ai.embeddings.service import embed_batch
from ai.llm.gateway import extract_structured_profile
from apps.profiles.models import CandidateProfile, Education, Experience, Project, SkillClaim
from apps.profiles.skills import get_or_create_skill

from .models import Document, DocumentChunk
from .parsing import UnextractableDocumentError, extract_text, split_into_sections

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def parse_document(self, document_id: int):
    try:
        document = Document.objects.get(id=document_id)
    except Document.DoesNotExist:
        logger.warning("parse_document: document %s no longer exists, skipping", document_id)
        return

    try:
        _run_pipeline(document)
    except UnextractableDocumentError as exc:
        document.status = Document.Status.NEEDS_REVIEW
        document.error_message = str(exc)
        document.save(update_fields=["status", "error_message"])
        logger.info("Document %s needs review: %s", document_id, exc)
    except Exception as exc:  # noqa: BLE001 — deliberately broad: any failure must be recorded, not swallowed
        logger.exception("parse_document failed for document %s", document_id)
        try:
            raise self.retry(exc=exc)
        except self.MaxRetriesExceededError:
            document.status = Document.Status.FAILED
            document.error_message = str(exc)
            document.save(update_fields=["status", "error_message"])


def _run_pipeline(document: Document) -> None:
    document.status = Document.Status.PARSING
    document.save(update_fields=["status"])

    raw_text = extract_text(document.file.path, document.file.name)
    document.raw_text = raw_text
    document.save(update_fields=["raw_text"])

    chunks = split_into_sections(raw_text)
    DocumentChunk.objects.filter(document=document).delete()
    DocumentChunk.objects.bulk_create(
        [
            DocumentChunk(
                document=document,
                section=c.section,
                content=c.content,
                order=c.order,
                metadata={"candidate_id": document.owner_id, "document_type": document.document_type},
            )
            for c in chunks
        ]
    )

    document.status = Document.Status.EXTRACTING
    document.save(update_fields=["status"])

    extracted = extract_structured_profile(raw_text)
    _apply_extraction_to_profile(document, extracted)

    document.status = Document.Status.EMBEDDING
    document.save(update_fields=["status"])
    _embed_chunks(document)

    document.status = Document.Status.COMPLETED
    document.processed_at = timezone.now()
    document.save(update_fields=["status", "processed_at"])


def _embed_chunks(document: Document) -> None:
    chunks = list(document.chunks.all())
    if not chunks:
        return
    vectors = embed_batch([c.content for c in chunks])
    for chunk, vector in zip(chunks, vectors):
        chunk.embedding = vector
    DocumentChunk.objects.bulk_update(chunks, ["embedding"])


@transaction.atomic
def _apply_extraction_to_profile(document: Document, extracted: dict) -> None:
    profile, _ = CandidateProfile.objects.get_or_create(user=document.owner)

    if document.document_type == Document.DocumentType.RESUME:
        if extracted.get("full_name") and not profile.full_name:
            profile.full_name = extracted["full_name"]
        if extracted.get("professional_title") and not profile.professional_title:
            profile.professional_title = extracted["professional_title"]
        if extracted.get("location") and not profile.location:
            profile.location = extracted["location"]
        profile.save()

    for edu in extracted.get("education", []):
        Education.objects.get_or_create(
            profile=profile,
            degree=edu.get("degree", ""),
            institution=edu.get("institution", ""),
            defaults={
                "start_date": edu.get("start_date") or None,
                "end_date": edu.get("end_date") or None,
                "gpa": edu.get("gpa") or "",
            },
        )

    for exp in extracted.get("experience", []):
        experience, _ = Experience.objects.get_or_create(
            profile=profile,
            company=exp.get("company", ""),
            role=exp.get("role", ""),
            defaults={
                "start_date": exp.get("start_date") or None,
                "end_date": exp.get("end_date") or None,
                "is_current": exp.get("is_current", False),
                "responsibilities": exp.get("responsibilities", ""),
            },
        )
        for tech_name in exp.get("technologies", []):
            skill = get_or_create_skill(tech_name)
            experience.technologies.add(skill)

    for proj in extracted.get("projects", []):
        project, _ = Project.objects.get_or_create(
            profile=profile,
            name=proj.get("name", ""),
            defaults={
                "description": proj.get("description", ""),
                "source_url": proj.get("source_url") or "",
            },
        )
        for tech_name in proj.get("technologies", []):
            skill = get_or_create_skill(tech_name)
            project.technologies.add(skill)

    for claim in extracted.get("skill_claims", []):
        skill = get_or_create_skill(claim["skill"])
        SkillClaim.objects.get_or_create(
            profile=profile,
            skill=skill,
            source_document=document,
            defaults={"raw_text": claim.get("raw_text", "")},
        )
