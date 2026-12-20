from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from chat.privacy import ensure_can_view, get_convo_or_404

from .models import Dare
from .services import accept_dare, decline_dare, serialize_dare


class ActiveDareView(APIView):
    def get(self, request, pk):
        convo = get_convo_or_404(pk)
        ensure_can_view(request.user, convo)
        dare = (
            Dare.objects.select_related("proposed_by", "accepted_by")
            .filter(conversation=convo, status=Dare.Status.PENDING)
            .order_by("-created_at")
            .first()
        )
        return Response({"dare": serialize_dare(dare) if dare else None})


class DareAcceptView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, dare_id):
        result, err = accept_dare(dare_id, request.user)
        if err == "not_found":
            return Response({"detail": "Dare not found."}, status=404)
        if err == "forbidden":
            return Response({"detail": "Only participants can accept dares."}, status=403)
        if err == "already_resolved":
            return Response({"detail": "This dare is no longer pending."}, status=409)
        return Response(result, status=200)


class DareDeclineView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, dare_id):
        result, err = decline_dare(dare_id, request.user)
        if err == "not_found":
            return Response({"detail": "Dare not found."}, status=404)
        if err == "forbidden":
            return Response({"detail": "Only participants can decline dares."}, status=403)
        if err == "already_resolved":
            return Response({"detail": "This dare is no longer pending."}, status=409)
        return Response({"dare": result}, status=200)