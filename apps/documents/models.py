from django.conf import settings
from django.db import models
from pgvector.django import VectorField

EMBEDDING_DIM = 384  # matches ai/embeddings/service.py's default model — keep these in sync


def upload_path(instance, filename):
    return f"documents/{instance.owner_id}/{filename}"


class Document(models.Model):
    """A single evidence source: an uploaded file (CV, certificate, project
    doc) OR a pulled source with no file (a GitHub repository's README).

    Reusing this one model — rather than a parallel table per source type —
    keeps the chunk/retrieval pipeline (parsing, chunking, embedding, Hybrid
    RAG) source-agnostic: apps/github_intelligence writes rows here the same
    way apps/documents does for uploads, just with `file` empty and
    `source_url` set instead.

    status tracks the async parsing lifecycle described in the README:
    queued -> parsing -> extracting -> embedding -> completed (or failed).
    """

    class DocumentType(models.TextChoices):
        RESUME = "resume", "Resume/CV"
        CERTIFICATE = "certificate", "Certificate"
        PROJECT_DOC = "project_doc", "Project Documentation"
        GITHUB_REPO = "github_repo", "GitHub Repository"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        PARSING = "parsing", "Parsing"
        EXTRACTING = "extracting", "Extracting"
        EMBEDDING = "embedding", "Embedding"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        NEEDS_REVIEW = "needs_review", "Needs Review"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="documents")
    file = models.FileField(upload_to=upload_path, blank=True, null=True)
    source_url = models.URLField(blank=True, help_text="Set instead of `file` for pulled sources, e.g. a GitHub repo URL.")
    document_type = models.CharField(max_length=20, choices=DocumentType.choices, default=DocumentType.OTHER)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    error_message = models.TextField(blank=True)
    raw_text = models.TextField(blank=True, help_text="Full extracted text, pre-chunking.")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.get_document_type_display()} ({self.status}) — {self.owner}"


class DocumentChunk(models.Model):
    """A retrieval unit — the thing Hybrid RAG (ai/rag) actually searches
    over. `embedding` backs dense/vector retrieval; `content` backs lexical
    retrieval; `metadata` (candidate_id, document_type, source) backs
    filtering. See ai/rag/retrieval.py for how these three combine.

    `embedding` is nullable because chunks exist in a "not yet embedded"
    state between the `extracting` and `embedding` pipeline stages (see
    apps/documents/tasks.py) — retrieval code must be written to tolerate
    NULL embeddings (skip them / fall back to lexical-only) rather than
    assume every chunk always has one.
    """

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    section = models.CharField(max_length=100, blank=True, help_text="e.g. experience, projects, education, readme")
    content = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    order = models.PositiveIntegerField(default=0)
    embedding = VectorField(dimensions=EMBEDDING_DIM, null=True, blank=True)

    class Meta:
        ordering = ["order"]
        indexes = [
            # IVFFlat needs the table to have rows before it's useful (it's
            # built from a sample of existing data), so in a real deployment
            # this index is created via a separate migration/management
            # command run after initial data load, not at table-creation
            # time. Left as a plain B-tree-backed model index here; see
            # ai/rag/README.md for the ANN-index creation step.
        ]
