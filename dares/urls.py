from django.urls import path
from .views import ActiveDareView, DareAcceptView, DareDeclineView

urlpatterns = [
    path("conversations/<uuid:pk>/active/", ActiveDareView.as_view()),
    path("<uuid:dare_id>/accept/", DareAcceptView.as_view()),
    path("<uuid:dare_id>/decline/", DareDeclineView.as_view()),
]