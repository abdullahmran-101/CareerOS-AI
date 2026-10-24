import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("jobs", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="CareerAnalysis",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(
                    choices=[("queued", "Queued"), ("running", "Running"), ("completed", "Completed"), ("failed", "Failed")],
                    default="queued", max_length=20)),
                ("readiness_score", models.FloatField(blank=True, null=True)),
                ("breakdown", models.JSONField(blank=True, default=list)),
                ("strengths", models.JSONField(blank=True, default=list)),
                ("gaps", models.JSONField(blank=True, default=list)),
                ("path_to_target", models.JSONField(blank=True, default=list)),
                ("roadmap", models.JSONField(blank=True, default=dict)),
                ("interview_questions", models.JSONField(blank=True, default=list)),
                ("profile_summary", models.JSONField(blank=True, default=dict)),
                ("agent_trace", models.JSONField(blank=True, default=list, help_text="Ordered agent-graph node executions.")),
                ("error_message", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("job", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="analyses", to="jobs.jobdescription")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="career_analyses", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name_plural": "career analyses", "ordering": ["-created_at"]},
        ),
    ]
