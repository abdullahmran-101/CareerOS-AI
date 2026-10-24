from django.conf import settings
from rest_framework import serializers

from .models import Document

ALLOWED_EXTENSIONS = (".pdf", ".docx", ".txt")


class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = [
            "id", "file", "document_type", "status", "error_message",
            "uploaded_at", "processed_at",
        ]
        read_only_fields = ["id", "status", "error_message", "uploaded_at", "processed_at"]

    def validate_file(self, file):
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if file.size > max_bytes:
            raise serializers.ValidationError(f"File exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit.")
        if not file.name.lower().endswith(ALLOWED_EXTENSIONS):
            raise serializers.ValidationError(f"Unsupported file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}")
        return file


class DocumentChunkSerializer(serializers.Serializer):
    section = serializers.CharField()
    content = serializers.CharField()
    order = serializers.IntegerField()
