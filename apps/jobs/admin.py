from django.contrib import admin

from .models import JobDescription, JobRequirement


@admin.register(JobDescription)
class JobDescriptionAdmin(admin.ModelAdmin):
    list_display = ["id", "title", "owner", "seniority", "status", "created_at"]
    list_filter = ["status", "seniority"]


@admin.register(JobRequirement)
class JobRequirementAdmin(admin.ModelAdmin):
    list_display = ["id", "job", "skill", "importance"]
    list_filter = ["importance"]
