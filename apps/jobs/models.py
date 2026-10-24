from django.conf import settings
from django.db import models

from apps.profiles.models import Skill


class JobDescription(models.Model):
    """A target job the candidate pasted in (README: Job Description
    Intelligence module). Owned by a user (not shared) so different
    candidates' analyses against the "same" job posting stay isolated —
    simpler than deduplicating postings across users, and avoids one
    candidate's analysis leaking into another's via a shared row.
    """

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        PARSING = "parsing", "Parsing"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="job_descriptions")
    title = models.CharField(max_length=255, blank=True)
    raw_text = models.TextField()
    seniority = models.CharField(
        max_length=20,
        choices=[("junior", "Junior"), ("mid", "Mid"), ("senior", "Senior"), ("unknown", "Unknown")],
        default="unknown",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title or f"Job #{self.id}"


class JobRequirement(models.Model):
    """One extracted requirement, weighted by importance. This weighting is
    what turns 'candidate has 7 of 10 listed skills' into something closer
    to the README's actual scoring formula (Skill Match + Evidence Strength
    - Skill Gaps, weighted by requirement importance) rather than a flat
    count.
    """

    class Importance(models.TextChoices):
        HIGH = "high", "High"
        MEDIUM = "medium", "Medium"
        LOW = "low", "Low"

    job = models.ForeignKey(JobDescription, on_delete=models.CASCADE, related_name="requirements")
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="job_requirements")
    importance = models.CharField(max_length=10, choices=Importance.choices, default=Importance.MEDIUM)
    raw_text = models.TextField(blank=True, help_text="The phrase this requirement was extracted from, if available.")

    class Meta:
        unique_together = ("job", "skill")
