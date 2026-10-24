from django.conf import settings
from django.db import models

from apps.jobs.models import JobDescription


class CareerAnalysis(models.Model):
    """One run of the career-analysis agent graph for (user, job). Every run is
    kept, so readiness can be tracked over time (README: Continuous Career
    Profile): re-run after adding a repo and compare against earlier snapshots.
    """

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="career_analyses")
    job = models.ForeignKey(JobDescription, on_delete=models.CASCADE, related_name="analyses")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    readiness_score = models.FloatField(null=True, blank=True)
    breakdown = models.JSONField(default=list, blank=True)
    strengths = models.JSONField(default=list, blank=True)
    gaps = models.JSONField(default=list, blank=True)
    path_to_target = models.JSONField(default=list, blank=True)
    roadmap = models.JSONField(default=dict, blank=True)
    interview_questions = models.JSONField(default=list, blank=True)
    profile_summary = models.JSONField(default=dict, blank=True)
    agent_trace = models.JSONField(default=list, blank=True, help_text="Ordered agent-graph node executions.")
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "career analyses"

    def __str__(self):
        return f"Analysis #{self.id} ({self.status})"
