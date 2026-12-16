from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import NotAuthenticated, NotFound

from .models import Conversation, UserBlock

WATCH_RANK = {"public": 0, "members": 1, "private": 2}


def _pref(user, name, default):
    profile = getattr(user, "profile", None)   # missing profile -> default
    return getattr(profile, name, default) if profile else default


def get_convo_or_404(pk):
    return get_object_or_404(
        Conversation.objects.select_related("user_one__profile", "user_two__profile"),
        pk=pk,
    )


def is_participant(user, convo):
    return user.is_authenticated and user.pk in (convo.user_one_id, convo.user_two_id)


def typing_mode(user):
    return _pref(user, "typing_mode", "live")


def watch_mode(convo):
    modes = [_pref(u, "watch_mode", "public") for u in (convo.user_one, convo.user_two)]
    return max(modes, key=lambda m: WATCH_RANK.get(m, 0))      # stricter wins


def comments_allowed(convo):
    return all(_pref(u, "allow_comments", True) for u in (convo.user_one, convo.user_two))


def can_view(user, convo):
    if is_participant(user, convo):
        return True
    mode = watch_mode(convo)
    if mode == "public":
        return True
    if mode == "members":
        return user.is_authenticated
    return False


def ensure_can_view(user, convo):
    """For API views: 401 if login would help, otherwise 404 (don't reveal it exists)."""
    if can_view(user, convo):
        return
    if not user.is_authenticated and watch_mode(convo) == "members":
        raise NotAuthenticated()
    raise NotFound()


def commenter_blocked(user, convo):
    return UserBlock.objects.filter(
        blocker_id__in=[convo.user_one_id, convo.user_two_id], blocked=user
    ).exists()


def visible_to(qs, user):
    """Chats this user may see in feeds (their own chats always included)."""
    hidden = ["private"] if user.is_authenticated else ["members", "private"]
    ok = ~Q(user_one__profile__watch_mode__in=hidden) & ~Q(user_two__profile__watch_mode__in=hidden)
    if user.is_authenticated:
        ok |= Q(user_one=user) | Q(user_two=user)
    return qs.filter(ok)


def rankable(qs):
    """Only public chats where neither person opted out of rankings."""
    return (
        qs.exclude(user_one__profile__watch_mode__in=["members", "private"])
        .exclude(user_two__profile__watch_mode__in=["members", "private"])
        .exclude(user_one__profile__show_in_rankings=False)
        .exclude(user_two__profile__show_in_rankings=False)
    )