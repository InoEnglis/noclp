from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from .models import Profile
from django.utils.http import url_has_allowed_host_and_scheme
from chat.models import Conversation, UserBlock

from .forms import ProfileForm

User = get_user_model()


TYPING_HINTS = {
    "live": "Others see every keystroke as you type.",
    "delayed": "Others see your message in chunks, not letter by letter.",
    "off": "Others can't see anything until you send.",
}
WATCH_HINTS = {
    "public": "Anyone with the link can watch.",
    "members": "Only logged-in users can watch.",
    "private": "Only the two participants can see the chat.",
}


def _choices_with_hints(model_field, hints):
    # Builds (value, label, hint) tuples, which is what the template unpacks
    return [(v, label, hints.get(v, "")) for v, label in model_field.choices]


@login_required
def profile_redirect(request):
    """/accounts/profile/ -> your own profile."""
    return redirect("profile-detail", username=request.user.username)


def profile_detail(request, username):
    """Public profile page. Owners also see the edit form."""
    profile = get_object_or_404(User, username=username)
    is_me = request.user.is_authenticated and request.user.pk == profile.pk

    qs = (
        Conversation.objects.select_related("user_one", "user_two")
        .filter(Q(user_one=profile) | Q(user_two=profile))
        .filter(last_message_at__isnull=False)
        .order_by("-last_message_at")
    )
    return render(
        request,
        "accounts/profile.html",
        {
            "profile": profile,
            "is_me": is_me,
            "convo_count": qs.count(),
            "convos": qs[:30],
        },
    )


@login_required
@require_POST
def update_profile(request):
    user = request.user
    old_avatar = user.avatar.name  # remember it so the old file can be deleted

    form = ProfileForm(request.POST, request.FILES, instance=user)
    if form.is_valid():
        form.save()
        if old_avatar and old_avatar != user.avatar.name:
            user.avatar.storage.delete(old_avatar)
        messages.success(request, "Profile updated.")
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    return redirect("profile-detail", username=user.username)


from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required

# accounts/views.py
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import Profile

@login_required
def chat_settings(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)

    next_url = request.GET.get("next", "")
    if next_url and not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        next_url = ""

    if request.method == "POST":
        action = request.POST.get("action", "save")
        section = request.POST.get("form_section")

        if action == "save" and section == "appearance":
            color = request.POST.get("chat_bubble_color", "")
            if color.startswith("#") and len(color) == 7:
                profile.chat_bubble_color = color
                profile.save(update_fields=["chat_bubble_color"])
                messages.success(request, "Appearance saved.")
            else:
                messages.error(request, "Invalid color.")
                return redirect(request.get_full_path())

        elif action == "save" and section == "privacy":
            typing = request.POST.get("typing_mode")
            watch = request.POST.get("watch_mode")

            valid_typing = {v for v, _ in Profile._meta.get_field("typing_mode").choices}
            valid_watch = {v for v, _ in Profile._meta.get_field("watch_mode").choices}

            if typing in valid_typing:
                profile.typing_mode = typing
            if watch in valid_watch:
                profile.watch_mode = watch

            profile.show_in_rankings = "show_in_rankings" in request.POST
            profile.allow_comments = "allow_comments" in request.POST
            profile.save()
            messages.success(request, "Privacy settings saved.")

        elif action == "block":
            name = request.POST.get("username", "").strip()
            target = User.objects.filter(username=name).first()
            if not target:
                messages.error(request, "User not found.")
            elif target.pk == request.user.pk:
                messages.error(request, "You can't block yourself.")
            else:
                UserBlock.objects.get_or_create(blocker=request.user, blocked=target)
                messages.success(request, f"Blocked {target.username}.")

        elif action == "unblock":
            name = request.POST.get("username", "").strip()
            UserBlock.objects.filter(
                blocker=request.user, blocked__username=name
            ).delete()
            messages.success(request, f"Unblocked {name}.")

        # Preserve ?next= across the redirect
        return redirect(request.get_full_path())

    return render(request, "core/chat_settings.html", {
        "profile": profile,
        "next_url": next_url,
        "typing_choices": _choices_with_hints(Profile._meta.get_field("typing_mode"), TYPING_HINTS),
        "watch_choices": _choices_with_hints(Profile._meta.get_field("watch_mode"), WATCH_HINTS),
        "blocked": UserBlock.objects.filter(blocker=request.user).select_related("blocked"),
    })