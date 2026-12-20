from datetime import timedelta
import json
import re
from django.db import transaction
from django.utils import timezone
from rest_framework.renderers import JSONRenderer
from wallet.services import credit as credit_wallet
from chat.models import Conversation, Message
from chat.serializers import MessageSerializer
from realtime.publisher import channel_for, publish
from core.utils.moderation import check_text

from .models import Dare, DarePointLedger

DARE_RE = re.compile(r"^\s*/dare\s*:\s*(.+?)\s*$", re.DOTALL)
DEFAULT_DARE_POINTS = 100

class DareRejected(Exception):
    pass

def parse_dare_command(body: str) -> str | None:
    match = DARE_RE.match(body or "")
    if not match:
        return None
    prompt = " ".join(match.group(1).split())
    if not prompt:
        return None
    prompt = prompt[:280]

    # Moderation check
    result = check_text(prompt)
    if result["flagged"]:
        raise DareRejected("Dare contains content that violates community guidelines.")

    return prompt


DARE_TTL_SECONDS = 30

def serialize_dare(dare: Dare) -> dict:
    now = timezone.now()
    return {
        "id": str(dare.id),
        "conversation": str(dare.conversation_id),
        "comment_id": dare.comment_id,
        "proposed_by": dare.proposed_by.username,
        "prompt": dare.prompt,
        "reward_points": dare.reward_points,
        "status": dare.status,
        "accepted_by": dare.accepted_by.username if dare.accepted_by_id else None,
        "created_at": dare.created_at.isoformat(),
        "expires_at": dare.expires_at.isoformat(),
        "server_now": now.isoformat(),
    }


def create_dare_from_comment(comment) -> Dare | None:
    try:
        prompt = parse_dare_command(comment.body)
    except DareRejected:
        return None

    if not prompt:
        return None

    now = timezone.now()
    Dare.objects.filter(
        conversation=comment.conversation, status=Dare.Status.PENDING
    ).update(status=Dare.Status.CANCELLED, resolved_at=now)

    dare = Dare.objects.create(
        conversation=comment.conversation,
        comment=comment,
        proposed_by=comment.author,
        prompt=prompt,
        reward_points=DEFAULT_DARE_POINTS,
        expires_at=now + timedelta(seconds=DARE_TTL_SECONDS),
    )
    payload = serialize_dare(dare)
    transaction.on_commit(
        lambda: publish(f"comments:{comment.conversation_id}", "dare_created", payload)
    )
    return dare

def accept_dare(dare_id, user):
    with transaction.atomic():
        dare = (
            Dare.objects.select_for_update()
            .select_related("conversation", "proposed_by")
            .filter(pk=dare_id)
            .first()
        )
        

        if not dare:
            return None, "not_found"

        convo = dare.conversation
        if user.pk not in (convo.user_one_id, convo.user_two_id):
            return None, "forbidden"

        if dare.status != Dare.Status.PENDING:
            return None, "already_resolved"
        
        if dare.proposed_by_id == user.pk:
            return None, "self_dare"

        if timezone.now() >= dare.expires_at:
            dare.status = Dare.Status.EXPIRED
            dare.resolved_at = timezone.now()
            dare.save(update_fields=["status", "resolved_at"])
            return None, "expired"

        try:
            sender_color = user.profile.chat_bubble_color
        except AttributeError:
            sender_color = "#2a2a2a"

        msg = Message.objects.create(
            conversation=convo,
            sender=user,
            body=dare.prompt,
            sender_color=sender_color,
        )
        Conversation.objects.filter(pk=convo.pk).update(last_message_at=msg.created_at)

        dare.status = Dare.Status.ACCEPTED
        dare.accepted_by = user
        dare.sent_message = msg
        dare.resolved_at = timezone.now()
        dare.save(update_fields=["status", "accepted_by", "sent_message", "resolved_at"])

        DarePointLedger.objects.get_or_create(
            dare=dare,
            defaults={"user": user, "delta": dare.reward_points},
        )
        
        credit_wallet(
        user,
        dare.reward_points,
        reason="dare_accept",
        reference_id=str(dare.id),
        idempotency_key=f"dare:{dare.id}:{user.pk}",
        )

        msg_payload = json.loads(JSONRenderer().render(MessageSerializer(msg).data))
        dare_payload = serialize_dare(dare)

        transaction.on_commit(
            lambda: publish(channel_for(convo.pk), "message", msg_payload)
        )
        transaction.on_commit(
            lambda: publish(f"comments:{convo.pk}", "dare_resolved", dare_payload)
        )

    return {"dare": dare_payload, "message": msg_payload}, None


def decline_dare(dare_id, user):
    with transaction.atomic():
        dare = (
            Dare.objects.select_for_update()
            .select_related("conversation")
            .filter(pk=dare_id)
            .first()
        )
        if not dare:
            return None, "not_found"
        convo = dare.conversation
        if user.pk not in (convo.user_one_id, convo.user_two_id):
            return None, "forbidden"
        if dare.status != Dare.Status.PENDING:
            return None, "already_resolved"

        dare.status = Dare.Status.DECLINED
        dare.accepted_by = user
        dare.resolved_at = timezone.now()
        dare.save(update_fields=["status", "accepted_by", "resolved_at"])

        payload = serialize_dare(dare)
        transaction.on_commit(
            lambda: publish(f"comments:{convo.pk}", "dare_resolved", payload)
        )
    return payload, None