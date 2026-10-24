from django.urls import path

from .views import AnswerView, InterviewCreateView, InterviewDetailView

urlpatterns = [
    path("interviews/", InterviewCreateView.as_view(), name="interview-create"),
    path("interviews/<int:pk>/", InterviewDetailView.as_view(), name="interview-detail"),
    path("interviews/<int:pk>/questions/<int:qid>/answer/", AnswerView.as_view(), name="interview-answer"),
]
