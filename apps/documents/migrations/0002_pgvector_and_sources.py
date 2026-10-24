import apps.documents.models
import pgvector.django
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("documents", "0001_initial"),
    ]

    operations = [
        # Must run before any VectorField is created — this is what makes
        # `vector` a valid Postgres column type in this database.
        pgvector.django.VectorExtension(),
        migrations.AlterField(
            model_name="document",
            name="file",
            field=models.FileField(blank=True, null=True, upload_to=apps.documents.models.upload_path),
        ),
        migrations.AddField(
            model_name="document",
            name="source_url",
            field=models.URLField(blank=True, help_text="Set instead of `file` for pulled sources, e.g. a GitHub repo URL."),
        ),
        migrations.AlterField(
            model_name="document",
            name="document_type",
            field=models.CharField(
                choices=[
                    ("resume", "Resume/CV"),
                    ("certificate", "Certificate"),
                    ("project_doc", "Project Documentation"),
                    ("github_repo", "GitHub Repository"),
                    ("other", "Other"),
                ],
                default="other",
                max_length=20,
            ),
        ),
        migrations.AlterField(
            model_name="documentchunk",
            name="section",
            field=models.CharField(blank=True, help_text="e.g. experience, projects, education, readme", max_length=100),
        ),
        migrations.AddField(
            model_name="documentchunk",
            name="embedding",
            field=pgvector.django.VectorField(blank=True, dimensions=384, null=True),
        ),
    ]
