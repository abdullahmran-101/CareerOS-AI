from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

urlpatterns = [
    path("", TemplateView.as_view(template_name="index.html"), name="index"),
    path("admin/", admin.site.urls),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.profiles.urls")),
    path("api/", include("apps.documents.urls")),
    path("api/", include("apps.github_intelligence.urls")),
    path("api/", include("apps.jobs.urls")),
    path("api/", include("apps.evidence.urls")),
    path("api/", include("apps.matching.urls")),
    path("api/", include("apps.interviews.urls")),
]
