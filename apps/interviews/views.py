from django.utils import timezone
from rest_framework import status
from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ai.llm.gateway import evaluate_interview_answer
from apps.matching.models import CareerAnalysis

from .models import Interview, InterviewQuestion
from .serializers import InterviewQuestionSerializer, InterviewSerializer


class InterviewCreateView(APIView):
    """POST /api/interviews/ {"analysis_id": N} -> personalised session built
    from the analysis' interview_questions (projects + gaps + strengths)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        analysis = CareerAnalysis.objects.filter(
            id=request.data.get("analysis_id"), owner=request.user, status=CareerAnalysis.Status.COMPLETED
        ).first()
        if analysis is None:
            return Response({"analysis_id": ["Completed analysis not found."]}, status=status.HTTP_404_NOT_FOUND)
        interview = Interview.objects.create(owner=request.user, analysis=analysis)
        InterviewQuestion.objects.bulk_create([
            InterviewQuestion(interview=interview, order=i, question=q["question"],
                              focus_skill=q.get("focus_skill", ""), kind=q.get("kind", ""))
            for i, q in enumerate(analysis.interview_questions)
        ])
        return Response(InterviewSerializer(interview).data, status=status.HTTP_201_CREATED)


class InterviewDetailView(RetrieveAPIView):
    serializer_class = InterviewSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Interview.objects.filter(owner=self.request.user).prefetch_related("questions")


class AnswerView(APIView):
    """POST /api/interviews/{id}/questions/{qid}/answer/ {"answer": "..."} —
    evaluated synchronously; the response says whether the LLM or the heuristic
    scorer produced the scores ("method")."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk, qid):
        question = InterviewQuestion.objects.filter(id=qid, interview_id=pk, interview__owner=request.user).first()
        if question is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        answer = (request.data.get("answer") or "").strip()
        if not answer:
            return Response({"answer": ["This field is required."]}, status=status.HTTP_400_BAD_REQUEST)
        question.answer = answer
        question.evaluation = evaluate_interview_answer(question.question, answer, question.focus_skill)
        question.answered_at = timezone.now()
        question.save()
        return Response(InterviewQuestionSerializer(question).data)
