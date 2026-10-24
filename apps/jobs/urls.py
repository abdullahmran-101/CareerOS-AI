from django.urls import path

from .views import JobDescriptionCreateView, JobDescriptionDetailView, JobDescriptionListView

urlpatterns = [
    path("jobs/", JobDescriptionCreateView.as_view(), name="job-create"),
    path("jobs/list/", JobDescriptionListView.as_view(), name="job-list"),
    path("jobs/<int:pk>/", JobDescriptionDetailView.as_view(), name="job-detail"),
]
