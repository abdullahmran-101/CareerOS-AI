from django.conf import settings
from django.db import models

from apps.matching.models import CareerAnalysis


class Interview(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="interviews")
    analysis = models.ForeignKey(CareerAnalysis, on_delete=models.CASCADE, related_name="interviews")
    created_at = models.DateTimeField(auto_now_add=True)


class InterviewQuestion(models.Model):
    interview = models.ForeignKey(Interview, on_delete=models.CASCADE, related_name="questions")
    order = models.PositiveIntegerField(default=0)
    question = models.TextField()
    focus_skill = models.CharField(max_length=150, blank=True)
    kind = models.CharField(max_length=20, blank=True)
    answer = models.TextField(blank=True)
    evaluation = models.JSONField(null=True, blank=True)
    answered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["order"]
