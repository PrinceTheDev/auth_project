from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from includes.helpers import api_response
from api.authentication.models import UserSession
from api.authentication.serializers import UserSessionSerializer


class SessionListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        sessions = UserSession.objects.filter(
            user=request.user,
        ).order_by("created_at")

        serializer = UserSessionSerializer(sessions, many=True)

        return api_response(
            message="Sessions retrived successfully.",
            data=serializer.data,
        )


class SessionRevokeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        session = get_object_or_404(
            UserSession,
            id=session_id,
            user=request.user,
        )

        session.revoke()

        return api_response(
            message="Session revoked succesfully.",
        )
