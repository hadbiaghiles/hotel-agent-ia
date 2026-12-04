"""Permissions DRF basées sur les groupes Admin / Reader.

- Admin : tout (GET, POST, PUT, PATCH, DELETE).
- Reader : lecture seule (GET, HEAD, OPTIONS). Toute écriture -> 403.
- Utilisateur non authentifié : 401 (géré par JWTAuthentication).
- Superuser : tout, comme Admin.
"""
from rest_framework.permissions import SAFE_METHODS, BasePermission


def est_admin(user) -> bool:
    """Superuser ou membre du groupe Admin."""
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or user.groups.filter(name="Admin").exists())
    )


class IsAdminOrReadOnly(BasePermission):
    """Lecture pour tous les utilisateurs authentifiés, écriture pour Admin."""

    message = "Écriture réservée au groupe Admin (lecture seule pour Reader)."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        return est_admin(request.user)


class IsAdminGroup(BasePermission):
    """Réservé au groupe Admin (utilisé pour le proxy agent)."""

    message = "Accès réservé au groupe Admin."

    def has_permission(self, request, view):
        return est_admin(request.user)
