from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import IsAuthenticated

from .models import CandidateProfile
from .serializers import CandidateProfileSerializer


class MyProfileView(RetrieveUpdateAPIView):
    """GET/PATCH /api/profile/me/

    Always resolves to the requesting user's own profile — there is no
    profile-by-id lookup here, since a candidate should only ever be able to
    see/edit their own data (see README: Security -> tenant isolation).
    """

    serializer_class = CandidateProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        profile, _ = CandidateProfile.objects.get_or_create(
            user=self.request.user,
            defaults={"full_name": self.request.user.username},
        )
        return profile
