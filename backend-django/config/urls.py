"""URLs principales : admin, auth JWT, API métier + proxy agent."""
from django.contrib import admin
from django.urls import include, path
from hotel.views import me
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/auth/me/", me, name="auth_me"),
    path("api/", include("hotel.urls")),
]
