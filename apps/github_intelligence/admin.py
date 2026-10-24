from django.contrib import admin

from .models import Repository


@admin.register(Repository)
class RepositoryAdmin(admin.ModelAdmin):
    list_display = ["id", "full_name", "profile", "primary_language", "analyzed_at"]
