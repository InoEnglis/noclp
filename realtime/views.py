import json
import time
import uuid

import jwt
from django.conf import settings
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from chat.privacy import can_view, typing_mode, watch_mode
from chat.models import Conversation

CID_COOKIE = "noclip_cid"


class AblyTokenView(APIView):
    permission_classes = [AllowAny]  # anyone can watch

    def get(self, request):
        try:
            convo_id = uuid.UUID(request.query_params.get("c", ""))
        except ValueError:
            return Response({"detail": "Missing or invalid conversation id"}, status=400)

        convo = (
            Conversation.objects.select_related("user_one__profile", "user_two__profile")
            .filter(pk=convo_id).first()
        )
        if convo is None:
            return Response({"detail": "Conversation not found"}, status=404)

        if not can_view(request.user, convo):
            if not request.user.is_authenticated and watch_mode(convo) == "members":
                return Response({"detail": "Log in to watch this chat"}, status=401)
            return Response({"detail": "Conversation not found"}, status=404)

        chat_ch = f"chat:{convo.pk}"
        live_ch = f"live:{convo.pk}"
        comments_ch = f"comments:{convo.pk}"

        is_participant = request.user.is_authenticated and request.user.pk in (
            convo.user_one_id, convo.user_two_id,
        )

        if is_participant:
            key = settings.ABLY_ROOT_KEY
            live_ops = ["subscribe", "presence"]
            if typing_mode(request.user) != "off":      # "Off" = no publish rights at all
                live_ops.append("publish")
            capability = {
                chat_ch: ["subscribe"],
                comments_ch: ["subscribe"],
                live_ch: live_ops,
            }
        else:
            key = settings.ABLY_SUBSCRIBE_KEY
            capability = {
                chat_ch: ["subscribe"],
                comments_ch: ["subscribe"],
                live_ch: ["subscribe", "presence"],
            }

        if not key:
            return Response({"detail": "Realtime not configured"}, status=503)

        # Stable ID per person: user id if logged in, else a cookie-based random id
        new_cookie = False
        if request.user.is_authenticated:
            client_id = f"user-{request.user.id}"
        else:
            client_id = request.COOKIES.get(CID_COOKIE)
            if not client_id:
                client_id = f"anon-{uuid.uuid4().hex}"
                new_cookie = True

        key_name, _, key_secret = key.partition(":")
        now = int(time.time())
        claims = {
            "iat": now,
            "exp": now + settings.ABLY_TOKEN_TTL,
            "x-ably-clientId": client_id,
            "x-ably-capability": json.dumps(capability),
        }
        token = jwt.encode(
            claims, key_secret, algorithm="HS256", headers={"kid": key_name}
        )

        response = Response({"token": token})
        if new_cookie:
            response.set_cookie(
                CID_COOKIE,
                client_id,
                max_age=60 * 60 * 24 * 365,
                httponly=True,
                samesite="Lax",
            )
        return response