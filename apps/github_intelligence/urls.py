from django.urls import path

from .views import ConnectRepositoryView, RepositoryListView

urlpatterns = [
    path("github/connect/", ConnectRepositoryView.as_view(), name="github-connect"),
    path("github/repositories/", RepositoryListView.as_view(), name="github-repositories"),
]
