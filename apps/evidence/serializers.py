from rest_framework import serializers

from .models import Evidence


class EvidenceSerializer(serializers.ModelSerializer):
    content = serializers.CharField(source="chunk.content", read_only=True)
    source = serializers.SerializerMethodField()

    class Meta:
        model = Evidence
        fields = ["id", "content", "source", "relevance_score"]

    def get_source(self, obj):
        return obj.chunk.metadata.get("source") or obj.chunk.document.document_type
