from rest_framework import serializers

from .models import Interview, InterviewQuestion


class InterviewQuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = InterviewQuestion
        fields = ["id", "order", "question", "focus_skill", "kind", "answer", "evaluation", "answered_at"]
        read_only_fields = fields


class InterviewSerializer(serializers.ModelSerializer):
    questions = InterviewQuestionSerializer(many=True, read_only=True)

    class Meta:
        model = Interview
        fields = ["id", "analysis", "created_at", "questions"]
        read_only_fields = fields
