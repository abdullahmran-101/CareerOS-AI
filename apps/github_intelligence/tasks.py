from __future__ import annotations

import logging

from celery import shared_task
from django.contrib.auth import get_user_model
from django.utils import timezone

from ai.embeddings.service import embed_batch
from apps.documents.models import Document, DocumentChunk
from apps.documents.parsing import chunk_github_repo
from apps.profiles.models import CandidateProfile

from .models import Repository
from .service import GitHubAPIError, analyze_repository

logger = logging.getLogger(__name__)
User = get_user_model()


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def analyze_github_repository(self, user_id: int, full_name: str):
    """full_name: 'owner/repo'. Mirrors apps.documents.tasks.parse_document's
    structure — status transitions, retry/failure handling — but writes into
    Repository + a synthetic Document rather than an uploaded-file Document.
    """
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        logger.warning("analyze_github_repository: user %s no longer exists", user_id)
        return

    profile, _ = CandidateProfile.objects.get_or_create(user=user)

    try:
        analysis = analyze_repository(full_name)
    except GitHubAPIError as exc:
        logger.info("GitHub analysis failed for %s: %s", full_name, exc)
        Repository.objects.update_or_create(
            profile=profile,
            full_name=full_name,
            defaults={"url": f"https://github.com/{full_name}", "engineering_signals": {"error": str(exc)}},
        )
        return
    except Exception as exc:  # noqa: BLE001
        logger.exception("analyze_github_repository failed for %s", full_name)
        raise self.retry(exc=exc) from exc

    document = Document.objects.create(
        owner=user,
        document_type=Document.DocumentType.GITHUB_REPO,
        source_url=analysis.url,
        raw_text=analysis.readme_text,
        status=Document.Status.EXTRACTING,
    )

    chunks = chunk_github_repo(
        analysis.readme_text, analysis.dependency_names, analysis.languages, analysis.engineering_signals
    )
    DocumentChunk.objects.bulk_create(
        [
            DocumentChunk(
                document=document,
                section=c.section,
                content=c.content,
                order=c.order,
                metadata={"candidate_id": user.id, "document_type": "github_repo", "source": full_name},
            )
            for c in chunks
        ]
    )

    document.status = Document.Status.EMBEDDING
    document.save(update_fields=["status"])
    stored_chunks = list(document.chunks.all())
    if stored_chunks:
        vectors = embed_batch([c.content for c in stored_chunks])
        for chunk, vector in zip(stored_chunks, vectors):
            chunk.embedding = vector
        DocumentChunk.objects.bulk_update(stored_chunks, ["embedding"])

    document.status = Document.Status.COMPLETED
    document.processed_at = timezone.now()
    document.save(update_fields=["status", "processed_at"])

    Repository.objects.update_or_create(
        profile=profile,
        full_name=full_name,
        defaults={
            "url": analysis.url,
            "primary_language": analysis.primary_language,
            "languages": analysis.languages,
            "dependency_names": analysis.dependency_names,
            "engineering_signals": analysis.engineering_signals,
            "document": document,
        },
    )
