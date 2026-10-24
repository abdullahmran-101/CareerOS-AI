import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("documents", "0001_initial"),
        ("profiles", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Repository",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("full_name", models.CharField(help_text="e.g. 'octocat/Hello-World'", max_length=255)),
                ("url", models.URLField()),
                ("primary_language", models.CharField(blank=True, max_length=100)),
                ("languages", models.JSONField(blank=True, default=dict, help_text="language -> byte count, from GitHub API")),
                ("dependency_names", models.JSONField(blank=True, default=list)),
                (
                    "engineering_signals",
                    models.JSONField(
                        blank=True,
                        default=dict,
                        help_text="e.g. {'has_tests': true, 'has_dockerfile': true, 'has_ci': false, 'has_k8s_manifests': false}",
                    ),
                ),
                ("analyzed_at", models.DateTimeField(auto_now=True)),
                (
                    "document",
                    models.OneToOneField(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="repository",
                        to="documents.document",
                    ),
                ),
                (
                    "profile",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="repositories",
                        to="profiles.candidateprofile",
                    ),
                ),
            ],
            options={
                "verbose_name_plural": "repositories",
                "unique_together": {("profile", "full_name")},
            },
        ),
    ]
