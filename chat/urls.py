from django.urls import path

from .views import ConversationListCreate, MessageListCreate, CommentListCreate, CommentDelete, BlockCreate
from .pages import ranking_data

urlpatterns = [
    path("conversations/", ConversationListCreate.as_view()),
    path("conversations/<uuid:pk>/messages/", MessageListCreate.as_view()),
    path("conversations/<uuid:pk>/comments/", CommentListCreate.as_view()),
    path("ranking/data/", ranking_data, name="ranking-data"),
    path("conversations/<uuid:pk>/comments/<int:comment_id>/", CommentDelete.as_view()),
    path("blocks/", BlockCreate.as_view()),
]