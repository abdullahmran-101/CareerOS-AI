import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("documents", "0002_pgvector_and_sources"),
        ("profiles", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Evidence",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("relevance_score", models.FloatField(help_text="RRF fusion score from Hybrid RAG retrieval, for ranking/debugging.")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "chunk",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="evidence_items",
                        to="documents.documentchunk",
                    ),
                ),
                (
                    "skill_claim",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="evidence_items",
                        to="profiles.skillclaim",
                    ),
                ),
            ],
            options={
                "ordering": ["-relevance_score"],
                "unique_together": {("skill_claim", "chunk")},
            },
        ),
    ]
