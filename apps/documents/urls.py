from django.urls import path

from .views import DocumentChunksView, DocumentDetailView, DocumentListView, DocumentUploadView

urlpatterns = [
    path("documents/", DocumentUploadView.as_view(), name="document-upload"),
    path("documents/list/", DocumentListView.as_view(), name="document-list"),
    path("documents/<int:pk>/", DocumentDetailView.as_view(), name="document-detail"),
    path("documents/<int:pk>/chunks/", DocumentChunksView.as_view(), name="document-chunks"),
]
