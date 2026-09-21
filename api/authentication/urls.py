from django.urls import include, path
from rest_framework import routers

from api.authentication.views.token_views import (
    LogoutAllView,
    LogoutView,
    SessionTokenObtainPairView,
    SessionTokenRefreshView,
)
from api.authentication.views.user_views import UserViewSet


user_router = routers.DefaultRouter(trailing_slash=False)
user_router.register("", UserViewSet, basename="user")


urlpatterns = [
    path(
        "auth/token",
        SessionTokenObtainPairView.as_view(),
        name="token_obtain_pair",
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
]
