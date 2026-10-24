from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import JobDescription
from .serializers import JobDescriptionSerializer
from .tasks import parse_job_description


class JobDescriptionCreateView(APIView):
    """POST /api/jobs/  {"raw_text": "..."} -> queues extraction, 202."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        raw_text = request.data.get("raw_text", "").strip()
        if not raw_text:
            return Response({"raw_text": ["This field is required."]}, status=status.HTTP_400_BAD_REQUEST)
        job = JobDescription.objects.create(owner=request.user, raw_text=raw_text)
        parse_job_description.delay(job.id)
        return Response(JobDescriptionSerializer(job).data, status=status.HTTP_202_ACCEPTED)


class JobDescriptionListView(ListAPIView):
    serializer_class = JobDescriptionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return JobDescription.objects.filter(owner=self.request.user).order_by("-created_at")


class JobDescriptionDetailView(RetrieveAPIView):
    serializer_class = JobDescriptionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return JobDescription.objects.filter(owner=self.request.user)
