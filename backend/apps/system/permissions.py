"""Permissions de l'application système."""

from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView


class IsSuperUser(BasePermission):
    """Réservé aux comptes superutilisateur (administrateurs)."""

    message = "Action réservée aux administrateurs."

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(request.user and request.user.is_authenticated and request.user.is_superuser)


class ReadOnlyOrSuperUser(IsSuperUser):
    """Lecture pour tout utilisateur connecté, modification pour les administrateurs."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        if request.method in SAFE_METHODS:
            return bool(request.user and request.user.is_authenticated)
        return super().has_permission(request, view)
