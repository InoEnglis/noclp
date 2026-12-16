from django.urls import path

from . import views

urlpatterns = [
    path("profile/", views.profile_redirect, name="profile"),
    path("profile/<str:username>/", views.profile_detail, name="profile-detail"),
    path("update-profile/", views.update_profile, name="update-profile"),
    path("settings/chat/", views.chat_settings, name="chat-settings"),
]