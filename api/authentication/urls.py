from django.urls import path

from api.authentication.views.token_views import (
    LogoutAllView,
    LogoutView,
    SessionTokenObtainPairView,
    SessionTokenRefreshView,
)

urlpatterns = [
    path("auth/token", SessionTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("auth/token/refresh", SessionTokenRefreshView.as_view(), name="token_refresh"),
    path("auth/logout", LogoutView.as_view(), name="logout"),
    path("auth/logout-all", LogoutAllView.as_view(), name="logout_all"),

]
