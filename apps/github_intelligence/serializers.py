from rest_framework import serializers

from .models import Repository


class RepositorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Repository
        fields = [
            "id", "full_name", "url", "primary_language", "languages",
            "dependency_names", "engineering_signals", "analyzed_at",
        ]


class ConnectRepoSerializer(serializers.Serializer):
    full_name = serializers.CharField(help_text="e.g. 'octocat/Hello-World'")

    def validate_full_name(self, value):
        if "/" not in value or value.count("/") != 1:
            raise serializers.ValidationError("Expected 'owner/repo' format.")
        return value
