from django.contrib import admin

from .models import Document, DocumentChunk


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ["id", "owner", "document_type", "status", "uploaded_at"]
    list_filter = ["status", "document_type"]


@admin.register(DocumentChunk)
class DocumentChunkAdmin(admin.ModelAdmin):
    list_display = ["id", "document", "section", "order"]
    list_filter = ["section"]
