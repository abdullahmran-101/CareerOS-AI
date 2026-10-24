from django.contrib import admin

from .models import CandidateProfile, Education, Experience, Project, Skill, SkillClaim

admin.site.register(CandidateProfile)
admin.site.register(Skill)
admin.site.register(Education)
admin.site.register(Experience)
admin.site.register(Project)
admin.site.register(SkillClaim)
