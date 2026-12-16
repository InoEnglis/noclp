from django.urls import path
from .views import AblyTokenView

urlpatterns = [
    path("token/", AblyTokenView.as_view()),
]