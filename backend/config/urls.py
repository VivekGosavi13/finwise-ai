from django.contrib import admin
from django.urls import include, path, re_path

from apps.core import views as core_views
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", core_views.health),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/auth/", include("apps.users.urls")),
    path("api/", include("apps.finance.urls")),
    path("api/", include("apps.budgets.urls")),
    path("api/", include("apps.savings.urls")),
    path("api/", include("apps.analytics.urls")),
    path("api/ai/", include("apps.ai_assistant.urls")),
    path("api/notifications/", include("apps.notifications.urls")),
    # React single-page app (client-side routes); API/admin/static paths are excluded.
    re_path(r"^(?!api/|admin/|static/)(?P<path>.*)$", core_views.spa),
]
