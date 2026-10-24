import logging

from celery import shared_task

from ai.llm.gateway import extract_job_requirements
from apps.profiles.skills import get_or_create_skill

from .models import JobDescription, JobRequirement

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def parse_job_description(self, job_id: int):
    try:
        job = JobDescription.objects.get(id=job_id)
    except JobDescription.DoesNotExist:
        logger.warning("parse_job_description: job %s no longer exists", job_id)
        return

    job.status = JobDescription.Status.PARSING
    job.save(update_fields=["status"])

    try:
        extracted = extract_job_requirements(job.raw_text)
    except Exception as exc:  # noqa: BLE001
        logger.exception("parse_job_description failed for job %s", job_id)
        try:
            raise self.retry(exc=exc)
        except self.MaxRetriesExceededError:
            job.status = JobDescription.Status.FAILED
            job.error_message = str(exc)
            job.save(update_fields=["status", "error_message"])
            return

    if extracted.get("title"):
        job.title = extracted["title"]
    if extracted.get("seniority"):
        job.seniority = extracted["seniority"]
    job.save(update_fields=["title", "seniority"])

    JobRequirement.objects.filter(job=job).delete()
    for req in extracted.get("requirements", []):
        skill = get_or_create_skill(req["skill"])
        JobRequirement.objects.get_or_create(
            job=job,
            skill=skill,
            defaults={"importance": req.get("importance", "medium"), "raw_text": req.get("raw_text", "")},
        )

    job.status = JobDescription.Status.COMPLETED
    job.save(update_fields=["status"])
