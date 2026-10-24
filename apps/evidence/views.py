from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.profiles.models import CandidateProfile, SkillClaim

from .engine import verify_all_claims_for_profile, verify_skill_claim
from .serializers import EvidenceSerializer


class VerifyAllClaimsView(APIView):
    """POST /api/evidence/verify/ — runs the Evidence Engine over every
    SkillClaim on the requesting user's profile. Synchronous (not a Celery
    task) for now: with a handful of claims this completes in well under a
    typical request timeout, and a synchronous response means the caller
    gets the updated strengths immediately rather than having to poll.
    Move this to a Celery task if claim counts grow large enough to change
    that tradeoff.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        profile, _ = CandidateProfile.objects.get_or_create(user=request.user)
        summary = verify_all_claims_for_profile(profile.id)
        return Response(summary)


class ClaimEvidenceView(APIView):
    """GET /api/evidence/claims/{claim_id}/ — the "Why?" drill-down
    (README: Module 9 — "Why am I not 90%?"). Re-runs verification for just
    this one claim so the result is always fresh, then returns the evidence
    chunks it found.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, claim_id):
        claim = SkillClaim.objects.filter(id=claim_id, profile__user=request.user).first()
        if claim is None:
            return Response(status=404)
        strength = verify_skill_claim(claim)
        evidence = claim.evidence_items.select_related("chunk__document").all()
        return Response(
            {
                "skill": claim.skill.name,
                "claim_text": claim.raw_text,
                "evidence_strength": strength,
                "evidence": EvidenceSerializer(evidence, many=True).data,
            }
        )
