from rest_framework import serializers

from .models import CandidateProfile, Education, Experience, Project, Skill, SkillClaim


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ["id", "name", "category"]


class EducationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Education
        fields = ["id", "degree", "institution", "start_date", "end_date", "gpa"]


class ExperienceSerializer(serializers.ModelSerializer):
    technologies = SkillSerializer(many=True, read_only=True)

    class Meta:
        model = Experience
        fields = [
            "id", "company", "role", "start_date", "end_date",
            "is_current", "responsibilities", "technologies",
        ]


class ProjectSerializer(serializers.ModelSerializer):
    technologies = SkillSerializer(many=True, read_only=True)

    class Meta:
        model = Project
        fields = ["id", "name", "description", "source_url", "technologies", "engineering_depth_score"]


class SkillClaimSerializer(serializers.ModelSerializer):
    skill = SkillSerializer(read_only=True)

    class Meta:
        model = SkillClaim
        fields = ["id", "skill", "raw_text", "evidence_strength", "created_at"]


class CandidateProfileSerializer(serializers.ModelSerializer):
    education = EducationSerializer(many=True, read_only=True)
    experience = ExperienceSerializer(many=True, read_only=True)
    projects = ProjectSerializer(many=True, read_only=True)
    skill_claims = SkillClaimSerializer(many=True, read_only=True)

    class Meta:
        model = CandidateProfile
        fields = [
            "id", "full_name", "professional_title", "location", "career_goals",
            "target_roles", "github_username", "portfolio_url",
            "education", "experience", "projects", "skill_claims",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
