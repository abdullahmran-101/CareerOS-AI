from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Repository
from .serializers import ConnectRepoSerializer, RepositorySerializer
from .tasks import analyze_github_repository


class ConnectRepositoryView(APIView):
    """POST /api/github/connect/  {"full_name": "owner/repo"}

    No OAuth flow yet — takes a public repo full_name directly and queues
    analysis. Real GitHub OAuth (connect account -> list private repos too)
    is a `Planned` extension; this covers the common case (candidate points
    CareerOS at their own public repos) without that complexity.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ConnectRepoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        full_name = serializer.validated_data["full_name"]
        analyze_github_repository.delay(request.user.id, full_name)
        return Response({"detail": f"Analysis queued for {full_name}."}, status=status.HTTP_202_ACCEPTED)


class RepositoryListView(ListAPIView):
    serializer_class = RepositorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Repository.objects.filter(profile__user=self.request.user).order_by("-analyzed_at")
