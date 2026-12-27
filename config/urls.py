from django.contrib import admin
from django.urls import path
from django.http import JsonResponse


def api_root(request):
    return JsonResponse({
        "name": "CoopGuard API",
        "description": "Cooperative Management Platform",
        "version": "1.0.0",
        "status": "operational",
        "endpoints": {
            "api": "/api/v1/",
            "authentication": "/api/v1/auth/",
            "cooperatives": "/api/v1/cooperatives/",
            "memberships": "/api/v1/memberships/",
            "dashboard": "/api/v1/dashboard/",
            "health": "/api/v1/health/",
        }
    })


def api_v1_root(request):
    return JsonResponse({
        "name": "CoopGuard API",
        "version": "v1",
        "endpoints": {
            "register": "/api/v1/auth/register/",
            "login": "/api/v1/auth/login/",
            "logout": "/api/v1/auth/logout/",
            "refresh": "/api/v1/auth/refresh/",
            "me": "/api/v1/auth/me/",
            "password_change": "/api/v1/auth/password/change/",
            "password_reset": "/api/v1/auth/password/reset/",
            "password_reset_confirm": "/api/v1/auth/password/reset/confirm/",
            "cooperatives": "/api/v1/cooperatives/",
            "memberships": "/api/v1/memberships/",
            "dashboard": "/api/v1/dashboard/",
            "health": "/api/v1/health/",
        }
    })


urlpatterns = [
    path("admin/", admin.site.urls),
    path("", api_root, name="api-root"),
    path("api/v1/", api_v1_root, name="api-v1-root"),
]