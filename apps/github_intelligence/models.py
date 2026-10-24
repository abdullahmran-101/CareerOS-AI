from django.db import models

from apps.documents.models import Document
from apps.profiles.models import CandidateProfile


class Repository(models.Model):
    """Analysis result for one connected GitHub repository (README: GitHub
    Intelligence module). The repo's README + dependency manifest content
    is stored as a Document/DocumentChunk pair (see
    apps.github_intelligence.service) so it flows through the same
    embedding/retrieval pipeline as uploaded CVs — this model holds the
    structured analysis derived *from* that content, not the content itself.
    """

    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="repositories")
    full_name = models.CharField(max_length=255, help_text="e.g. 'octocat/Hello-World'", unique=False)
    url = models.URLField()
    primary_language = models.CharField(max_length=100, blank=True)
    languages = models.JSONField(default=dict, blank=True, help_text="language -> byte count, from GitHub API")
    dependency_names = models.JSONField(default=list, blank=True)

    # Observable, deterministic signals — see service.py. Deliberately not an
    # LLM opinion score (README: "backed by observable repository evidence
    # rather than arbitrary LLM numbers").
    engineering_signals = models.JSONField(
        default=dict,
        blank=True,
        help_text="e.g. {'has_tests': true, 'has_dockerfile': true, 'has_ci': false, 'has_k8s_manifests': false}",
    )

    document = models.OneToOneField(
        Document, on_delete=models.SET_NULL, null=True, blank=True, related_name="repository"
    )
    analyzed_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("profile", "full_name")
        verbose_name_plural = "repositories"

    def __str__(self):
        return self.full_name
