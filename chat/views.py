import json

from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from realtime.publisher import channel_for, publish

from .models import Conversation, Message
from .serializers import ConversationSerializer, MessageSerializer

User = get_user_model()
from dares.services import create_dare_from_comment
from rest_framework.permissions import AllowAny, IsAuthenticated
from core.utils.moderation import validate_no_bad_content
from .models import Comment, UserBlock
from .privacy import (
    commenter_blocked, comments_allowed, ensure_can_view,
    get_convo_or_404, is_participant, visible_to,
)



class SendThrottle(UserRateThrottle):
    scope = "send"


def _int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


class ConversationListCreate(APIView):
    def get(self, request):
        """Public feed: conversations with recent activity first."""
        qs = visible_to(
        Conversation.objects.select_related("user_one", "user_two")
        .filter(last_message_at__isnull=False),
        request.user,
        ).order_by("-last_message_at")[:50]
        return Response(ConversationSerializer(qs, many=True).data)

    def post(self, request):
        """Start (or fetch) a conversation with another user by username."""
        other = get_object_or_404(User, username=request.data.get("username", ""))
        if other.pk == request.user.pk:
            return Response({"detail": "You can't chat with yourself."}, status=400)
        convo, created = Conversation.between(request.user, other)
        return Response(
            ConversationSerializer(convo).data, status=201 if created else 200
        )


class MessageListCreate(APIView):
    def get_throttles(self):
        throttles = super().get_throttles()
        if self.request.method == "POST":
            throttles.append(SendThrottle())
        return throttles

    def get(self, request, pk):
        """History for a conversation. Public.
        ?after=<id> returns newer messages (for reconnect catch-up);
        otherwise the latest `limit` messages."""
        convo = get_convo_or_404(pk)
        ensure_can_view(request.user, convo)
        limit = min(max(_int(request.query_params.get("limit"), 50), 1), 100)
        after = _int(request.query_params.get("after"), None)

        qs = convo.messages.select_related("sender")
        if after is not None:
            msgs = list(qs.filter(id__gt=after).order_by("id")[:limit])
        else:
            msgs = list(qs.order_by("-id")[:limit])[::-1]
        return Response(MessageSerializer(msgs, many=True).data)

    def post(self, request, pk):
        convo = get_convo_or_404(pk)
        ensure_can_view(request.user, convo)
        if request.user.pk not in (convo.user_one_id, convo.user_two_id):
            raise PermissionDenied("Only the two participants can send messages.")

        serializer = MessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        validate_no_bad_content(serializer.validated_data["body"])

        with transaction.atomic():
            try:
                sender_color = request.user.profile.chat_bubble_color
            except AttributeError:
                sender_color = "#2a2a2a"

            msg = serializer.save(
                conversation=convo, 
                sender=request.user,
                sender_color=sender_color # <--- Save the profile color
            )
            
            Conversation.objects.filter(pk=convo.pk).update(
                last_message_at=msg.created_at
            )
            
            payload = json.loads(JSONRenderer().render(MessageSerializer(msg).data))
            transaction.on_commit(
                lambda: publish(channel_for(convo.pk), "message", payload)
            )

        return Response(payload, status=201)
    
    
from rest_framework.permissions import AllowAny, IsAuthenticated
from .models import Comment
from .serializers import CommentSerializer


class CommentThrottle(UserRateThrottle):
    scope = "comment"


class CommentListCreate(APIView):
    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == "POST" else [AllowAny()]

    def get_throttles(self):
        throttles = super().get_throttles()
        if self.request.method == "POST":
            throttles.append(CommentThrottle())
        return throttles

    def get(self, request, pk):
        convo = get_convo_or_404(pk)
        ensure_can_view(request.user, convo)
        if not comments_allowed(convo):
            return Response([])

        limit = min(max(_int(request.query_params.get("limit"), 50), 1), 100)
        after = _int(request.query_params.get("after"), None)
        qs = convo.comments.select_related("author")
        if after is not None:
            items = list(qs.filter(id__gt=after).order_by("id")[:limit])
        else:
            items = list(qs.order_by("-id")[:limit])[::-1]
        return Response(CommentSerializer(items, many=True).data)

    def post(self, request, pk):
        convo = get_convo_or_404(pk)
        ensure_can_view(request.user, convo)
        if not comments_allowed(convo):
            raise PermissionDenied("Comments are turned off for this chat.")
        if not is_participant(request.user, convo) and commenter_blocked(request.user, convo):
            raise PermissionDenied("You can't comment on this chat.")

        serializer = CommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        validate_no_bad_content(serializer.validated_data["body"])
         
        with transaction.atomic():
            comment = serializer.save(conversation=convo, author=request.user)
            create_dare_from_comment(comment)
            payload = json.loads(JSONRenderer().render(CommentSerializer(comment).data))
            transaction.on_commit(
                lambda: publish(f"comments:{convo.pk}", "comment", payload)
            )
        return Response(payload, status=201)


class CommentDelete(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk, comment_id):
        convo = get_convo_or_404(pk)
        if not is_participant(request.user, convo):
            raise PermissionDenied("Only the two participants can delete comments.")
        comment = get_object_or_404(Comment, pk=comment_id, conversation=convo)
        comment.delete()
        publish(f"comments:{convo.pk}", "comment_deleted", {"id": comment_id})
        return Response(status=204)


class BlockCreate(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        target = get_object_or_404(User, username=request.data.get("username", ""))
        if target.pk == request.user.pk:
            return Response({"detail": "You can't block yourself."}, status=400)
        UserBlock.objects.get_or_create(blocker=request.user, blocked=target)
        return Response({"blocked": target.username}, status=201)


