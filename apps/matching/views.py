from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.jobs.models import JobDescription

from .models import CareerAnalysis
from .serializers import CareerAnalysisSerializer
from .tasks import run_career_analysis


class AnalysisCreateView(APIView):
    """POST /api/analysis/ {"job_id": N} -> queues the agent graph, returns 202."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        job = JobDescription.objects.filter(id=request.data.get("job_id"), owner=request.user).first()
        if job is None:
            return Response({"job_id": ["Job not found."]}, status=status.HTTP_404_NOT_FOUND)
        if job.status != JobDescription.Status.COMPLETED:
            return Response({"job_id": [f"Job is not parsed yet (status: {job.status})."]}, status=status.HTTP_400_BAD_REQUEST)
        analysis = CareerAnalysis.objects.create(owner=request.user, job=job)
        run_career_analysis.delay(analysis.id)
        return Response(CareerAnalysisSerializer(analysis).data, status=status.HTTP_202_ACCEPTED)


class AnalysisListView(ListAPIView):
    serializer_class = CareerAnalysisSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return CareerAnalysis.objects.filter(owner=self.request.user).select_related("job")


class AnalysisDetailView(RetrieveAPIView):
    serializer_class = CareerAnalysisSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return CareerAnalysis.objects.filter(owner=self.request.user).select_related("job")


class AnalysisHistoryView(APIView):
    """GET /api/analysis/history/?job_id=N -> readiness over time (oldest first)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = CareerAnalysis.objects.filter(owner=request.user, status=CareerAnalysis.Status.COMPLETED)
        if request.query_params.get("job_id"):
            qs = qs.filter(job_id=request.query_params["job_id"])
        return Response([
            {"id": a.id, "job": a.job_id, "readiness_score": a.readiness_score, "created_at": a.created_at}
            for a in qs.order_by("created_at")
        ])
