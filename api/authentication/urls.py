from django.urls import include, path
from rest_framework import routers

from api.authentication.views.token_views import (
    LogoutAllView,
    LogoutView,
    SessionTokenObtainPairView,
    SessionTokenRefreshView,
)
from api.authentication.views.user_views import UserViewSet
from api.authentication.views.session_views import SessionListView, SessionRevokeView


user_router = routers.DefaultRouter(trailing_slash=False)
user_router.register("", UserViewSet, basename="user")


urlpatterns = [
    path(
        "auth/login",
        SessionTokenObtainPairView.as_view(),
        name="login",
    ),
    path(
        "auth/token/refresh",
        SessionTokenRefreshView.as_view(),
        name="token_refresh",
    ),
    path(
        "auth/logout",
        LogoutView.as_view(),
        name="logout",
    ),
    path(
        "auth/logout-all",
        LogoutAllView.as_view(),
        name="logout_all",
    ),
    path("users/", include(user_router.urls)),
    path(
        "auth/sessions",
        SessionListView.as_view(),
        name="session-list",
    ),
    path(
        "auth/sessions/<uuid:session_id>/revoke",
        SessionRevokeView.as_view(),
        name="session-revoke",
    ),
]
