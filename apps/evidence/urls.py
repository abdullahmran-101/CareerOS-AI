from django.urls import path

from .views import ClaimEvidenceView, VerifyAllClaimsView

urlpatterns = [
    path("evidence/verify/", VerifyAllClaimsView.as_view(), name="evidence-verify"),
    path("evidence/claims/<int:claim_id>/", ClaimEvidenceView.as_view(), name="evidence-claim-detail"),
]
