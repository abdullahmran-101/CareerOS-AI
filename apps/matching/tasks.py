import logging

from celery import shared_task
from django.utils import timezone

from ai.agents.career_graph import run_career_graph

from .models import CareerAnalysis

logger = logging.getLogger(__name__)


@shared_task
def run_career_analysis(analysis_id: int):
    try:
        analysis = CareerAnalysis.objects.select_related("job").get(id=analysis_id)
    except CareerAnalysis.DoesNotExist:
        return
    analysis.status = CareerAnalysis.Status.RUNNING
    analysis.save(update_fields=["status"])
    try:
        state = run_career_graph({"analysis_id": analysis.id, "user_id": analysis.owner_id, "job_id": analysis.job_id})
    except Exception as exc:  # noqa: BLE001
        logger.exception("career analysis %s failed", analysis_id)
        analysis.status = CareerAnalysis.Status.FAILED
        analysis.error_message = str(exc)
        analysis.save(update_fields=["status", "error_message"])
        return

    analysis.agent_trace = state.get("trace", [])
    if state.get("error"):
        analysis.status = CareerAnalysis.Status.FAILED
        analysis.error_message = state["error"]
        analysis.save(update_fields=["status", "error_message", "agent_trace"])
        return

    report = state.get("report", {})
    analysis.readiness_score = report.get("readiness")
    analysis.breakdown = report.get("breakdown", [])
    analysis.strengths = report.get("strengths", [])
    analysis.gaps = report.get("gaps", [])
    analysis.path_to_target = report.get("path_to_target", [])
    analysis.roadmap = state.get("roadmap", {})
    analysis.interview_questions = state.get("questions", [])
    analysis.profile_summary = state.get("profile_summary", {})
    analysis.status = CareerAnalysis.Status.COMPLETED
    analysis.completed_at = timezone.now()
    analysis.save()
