from rest_framework import serializers

from apps.profiles.serializers import SkillSerializer

from .models import JobDescription, JobRequirement


class JobRequirementSerializer(serializers.ModelSerializer):
    skill = SkillSerializer(read_only=True)

    class Meta:
        model = JobRequirement
        fields = ["id", "skill", "importance", "raw_text"]


class JobDescriptionSerializer(serializers.ModelSerializer):
    requirements = JobRequirementSerializer(many=True, read_only=True)

    class Meta:
        model = JobDescription
        fields = ["id", "title", "raw_text", "seniority", "status", "error_message", "requirements", "created_at"]
        read_only_fields = ["id", "title", "seniority", "status", "error_message", "requirements", "created_at"]
