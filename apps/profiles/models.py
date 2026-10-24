from django.conf import settings
from django.db import models


class CandidateProfile(models.Model):
    """One-to-one with User. The structured, queryable view of a candidate.

    Populated in two ways:
      - directly by the user (title, career goals, target roles)
      - derived from parsed documents (see apps.documents.tasks.parse_document)
    """

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    full_name = models.CharField(max_length=255, blank=True)
    professional_title = models.CharField(max_length=255, blank=True)
    location = models.CharField(max_length=255, blank=True)
    career_goals = models.TextField(blank=True)
    target_roles = models.CharField(max_length=500, blank=True, help_text="Comma-separated target role titles.")
    github_username = models.CharField(max_length=255, blank=True)
    portfolio_url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.full_name or self.user.username


class Skill(models.Model):
    """A distinct skill/technology in the taxonomy. Shared across candidates
    so evidence and job requirements can reference the same canonical entity
    (e.g. 'Kubernetes' should be one row, not one per candidate).
    """

    name = models.CharField(max_length=150, unique=True)
    category = models.CharField(
        max_length=50,
        choices=[
            ("language", "Programming Language"),
            ("framework", "Framework/Library"),
            ("cloud", "Cloud/Infra"),
            ("database", "Database"),
            ("tool", "Tool"),
            ("soft_skill", "Soft Skill"),
            ("other", "Other"),
        ],
        default="other",
    )

    def __str__(self):
        return self.name


class Education(models.Model):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="education")
    degree = models.CharField(max_length=255)
    institution = models.CharField(max_length=255)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    gpa = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ["-end_date"]


class Experience(models.Model):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="experience")
    company = models.CharField(max_length=255)
    role = models.CharField(max_length=255)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=False)
    responsibilities = models.TextField(blank=True)
    technologies = models.ManyToManyField(Skill, blank=True, related_name="experience_uses")

    class Meta:
        ordering = ["-start_date"]


class Project(models.Model):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="projects")
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    source_url = models.URLField(blank=True, help_text="e.g. GitHub repo URL")
    technologies = models.ManyToManyField(Skill, blank=True, related_name="project_uses")
    # Populated later by the GitHub Intelligence module (Module 3) — left
    # nullable so this model doesn't have to change when that lands.
    engineering_depth_score = models.JSONField(null=True, blank=True)

    def __str__(self):
        return self.name


class SkillClaim(models.Model):
    """A claim of proficiency extracted from a candidate's CV/document, prior
    to evidence verification. This is the input to the Evidence Engine
    (apps.evidence, not yet built) — kept here for now since it's a direct
    product of profile extraction.
    """

    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="skill_claims")
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="claims")
    raw_text = models.TextField(help_text="The original sentence/phrase the claim was extracted from.")
    source_document = models.ForeignKey(
        "documents.Document", on_delete=models.CASCADE, related_name="skill_claims", null=True, blank=True
    )
    evidence_strength = models.CharField(
        max_length=20,
        choices=[
            ("unverified", "Unverified"),
            ("low", "Low"),
            ("medium", "Medium"),
            ("high", "High"),
        ],
        default="unverified",
        help_text="Set by the Evidence Engine once it exists. Defaults to unverified.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("profile", "skill", "source_document")
