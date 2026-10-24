from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Document
from .serializers import DocumentChunkSerializer, DocumentSerializer
from .tasks import parse_document


class DocumentUploadView(APIView):
    """POST /api/documents/  (multipart: file, document_type)

    Creates the Document row, enqueues async parsing, and returns
    immediately with 202 — mirrors the sequence diagram in the README
    (Background Processing section). The client polls GET
    /api/documents/{id}/ for status.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = DocumentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        document = serializer.save(owner=request.user, status=Document.Status.QUEUED)
        parse_document.delay(document.id)
        return Response(DocumentSerializer(document).data, status=status.HTTP_202_ACCEPTED)


class DocumentListView(ListAPIView):
    serializer_class = DocumentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # Tenant isolation: users can only ever see their own documents.
        return Document.objects.filter(owner=self.request.user).order_by("-uploaded_at")


class DocumentDetailView(RetrieveAPIView):
    serializer_class = DocumentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Document.objects.filter(owner=self.request.user)


class DocumentChunksView(APIView):
    """GET /api/documents/{id}/chunks/ — inspect what the parser extracted.
    Mainly useful during development to sanity-check section splitting.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        document = Document.objects.filter(owner=request.user, id=pk).first()
        if document is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        chunks = document.chunks.all()
        return Response(DocumentChunkSerializer(chunks, many=True).data)
