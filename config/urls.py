from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

# Import your pages from chat
from chat.pages import chat_page, home, start_chat, ranking_page
# Import the settings view from accounts
from accounts.views import chat_settings 

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api-auth/", include("rest_framework.urls")),
    path("api/realtime/", include("realtime.urls")),
    path("api/chat/", include("chat.urls")),
    path("accounts/", include("accounts.urls")),
    path("accounts/", include("allauth.urls")),
    
    # Settings route directly using the accounts view
    path("accounts/settings/chat/", chat_settings, name="chat-settings"),
    
    # Existing pages
    path("", home, name="home"),
    path("start/", start_chat, name="start-chat"),
    path("chat/<uuid:pk>/", chat_page, name="chat-page"),
    path("ranking/", ranking_page, name="ranking"),
    path("shop/", include("shop.urls")),
    path("api/dares/", include("dares.urls")),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)