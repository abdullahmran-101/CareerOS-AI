from rest_framework import serializers

from .models import CareerAnalysis


class CareerAnalysisSerializer(serializers.ModelSerializer):
    job_title = serializers.SerializerMethodField()

    class Meta:
        model = CareerAnalysis
        fields = [
            "id", "job", "job_title", "status", "readiness_score", "breakdown", "strengths", "gaps",
            "path_to_target", "roadmap", "interview_questions", "profile_summary", "agent_trace",
            "error_message", "created_at", "completed_at",
        ]
        read_only_fields = fields

    def get_job_title(self, obj):
        return obj.job.title or f"Job #{obj.job_id}"
