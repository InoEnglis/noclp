import uuid
from django.conf import settings
from django.db import models

DARE_TTL_SECONDS = 30

class Dare(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(
        "chat.Conversation", on_delete=models.CASCADE, related_name="dares"
    )
    comment = models.OneToOneField(
        "chat.Comment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dare",
    )
    proposed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="dares_proposed"
    )
    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dares_accepted",
    )
    prompt = models.CharField(max_length=280)
    reward_points = models.PositiveIntegerField(default=100)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    sent_message = models.OneToOneField(
        "chat.Message",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dare_source",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField()

    class Meta:
        indexes = [
            models.Index(fields=["conversation", "status", "-created_at"]),
        ]


class DarePointLedger(models.Model):
    dare = models.OneToOneField(Dare, on_delete=models.CASCADE, related_name="point_grant")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="dare_points"
    )
    delta = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)