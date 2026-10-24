from django.contrib import admin

from .models import CareerAnalysis


@admin.register(CareerAnalysis)
class CareerAnalysisAdmin(admin.ModelAdmin):
    list_display = ["id", "owner", "job", "status", "readiness_score", "created_at"]
    list_filter = ["status"]
