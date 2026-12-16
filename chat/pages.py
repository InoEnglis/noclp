from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST
from django.core.cache import cache
from django.http import JsonResponse
from django.urls import reverse

from .models import Conversation

User = get_user_model()

import logging
from concurrent.futures import ThreadPoolExecutor

import requests
from django.conf import settings

log = logging.getLogger(__name__)


def _viewer_count(pk):
    key_name, _, key_secret = settings.ABLY_ROOT_KEY.partition(":")
    base = settings.ABLY_REST_URL.rstrip("/")
    try:
        r = requests.get(
            f"{base}/channels/live%3A{pk}",
            auth=(key_name, key_secret),
            timeout=3,
        )
        r.raise_for_status()
        return r.json()["status"]["occupancy"]["metrics"]["presenceMembers"]
    except (requests.RequestException, KeyError, ValueError) as e:
        log.warning("Ably occupancy failed for %s: %s", pk, e)
        return 0


def build_ranking(limit=50):
    convos = list(
        Conversation.objects.select_related("user_one", "user_two")
        .filter(last_message_at__isnull=False)
        .order_by("-last_message_at")[:limit]
    )
    with ThreadPoolExecutor(max_workers=10) as pool:
        counts = list(pool.map(lambda c: _viewer_count(c.pk), convos))
    ranked = [{"convo": c, "viewers": n} for c, n in zip(convos, counts)]
    ranked.sort(key=lambda x: x["viewers"], reverse=True)
    return ranked


@login_required
def home(request):
    user = request.user
    base = Conversation.objects.select_related("user_one", "user_two")
    mine_q = Q(user_one=user) | Q(user_two=user)

    mine = base.filter(mine_q).order_by(
        F("last_message_at").desc(nulls_last=True), "-created_at"
    )
    live = (
    visible_to(base.filter(last_message_at__isnull=False).exclude(mine_q), user)
    .order_by("-last_message_at")[:30]
    )
    return render(request, "chat/home.html", {"mine": mine, "live": live})


def build_ranking(limit=50):
    convos = list(
        rankable(
            Conversation.objects.select_related("user_one", "user_two")
            .filter(last_message_at__isnull=False)
        ).order_by("-last_message_at")[:limit]
    )
    with ThreadPoolExecutor(max_workers=10) as pool:
        counts = list(pool.map(lambda c: _viewer_count(c.pk), convos))
    ranked = [{"convo": c, "viewers": n} for c, n in zip(convos, counts)]
    ranked.sort(key=lambda x: x["viewers"], reverse=True)
    return ranked


@login_required
@require_POST
def start_chat(request):
    name = request.POST.get("username", "").strip()
    other = User.objects.filter(username=name).first()
    if other is None:
        messages.error(request, f"No user named “{name}”.")
        return redirect("home")
    if other.pk == request.user.pk:
        messages.error(request, "You can't chat with yourself.")
        return redirect("home")
    convo, _ = Conversation.between(request.user, other)
    return redirect("chat-page", pk=convo.pk)


import requests
from django.conf import settings
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import ensure_csrf_cookie
from .models import Conversation

@ensure_csrf_cookie
def chat_page(request, pk):
    convo = get_convo_or_404(pk)
    user = request.user

    if not can_view(user, convo):
        if not user.is_authenticated and watch_mode(convo) == "members":
            return redirect_to_login(request.get_full_path())
        raise Http404

    can_send = is_participant(user, convo)
    mode = typing_mode(user) if can_send else "off"
    comments_on = comments_allowed(convo)

    people = [
        {"cid": f"user-{u.pk}", "username": u.username}
        for u in (convo.user_one, convo.user_two)
    ]
    config = {
        "convoId": str(convo.pk),
        "me": user.username if user.is_authenticated else None,
        "myClientId": f"user-{user.pk}" if user.is_authenticated else None,
        "canSend": can_send,
        "people": people,
        "typingMode": mode,
        "commentsOn": comments_on,
        "canModerate": can_send,
    }

    return render(
        request,
        "chat/chat.html",
        {
            "convo": convo,
            "config": config,
            "can_send": can_send,
            "people": people,
            "ranked_list": build_ranking(50)[:10],
            "typing_mode": mode,
            "comments_on": comments_on,
        },
    )
    

import requests
from django.conf import settings
from django.shortcuts import render
from .models import Conversation

def ranking_page(request):
    return render(request, "chat/ranking.html", {"ranked_list": build_ranking(50)})

def ranking_data(request):
    try:
        limit = min(max(int(request.GET.get("limit", 50)), 1), 50)
    except ValueError:
        limit = 50

    rows = cache.get("ranking:rows")
    if rows is None:
        rows = [
            {
                "url": reverse("chat-page", args=[r["convo"].pk]),
                "a": r["convo"].user_one.username,
                "b": r["convo"].user_two.username,
                "viewers": r["viewers"],
            }
            for r in build_ranking(50)
        ]
        cache.set("ranking:rows", rows, 5)  

    return JsonResponse({"rows": rows[:limit]})

from django.contrib.auth.views import redirect_to_login
from django.http import Http404

from .privacy import (
    can_view, comments_allowed, get_convo_or_404, is_participant,
    rankable, typing_mode, visible_to, watch_mode,
)