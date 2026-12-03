"""API de gestion des utilisateurs, réservée aux administrateurs."""

from __future__ import annotations

from typing import Any

from django.contrib.auth.models import User
from django.contrib.auth.validators import UnicodeUsernameValidator
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response

from apps.system import accounts
from apps.system.permissions import IsSuperUser


class UserSerializer(serializers.ModelSerializer):
    must_change_password = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "is_superuser",
            "is_active",
            "must_change_password",
            "last_login",
            "date_joined",
        )
        read_only_fields = fields

    def get_must_change_password(self, user: User) -> bool:
        profile = getattr(user, "airtracker_profile", None)
        return bool(profile and profile.must_change_password)


class UserCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150, validators=[UnicodeUsernameValidator()])
    email = serializers.EmailField(required=False, allow_blank=True, default="")

    def validate_username(self, value: str) -> str:
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Ce nom d'utilisateur est déjà pris.")
        return value


class UserStatusSerializer(serializers.Serializer):
    is_active = serializers.BooleanField(required=True)


class UserViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Liste, création, réinitialisation, désactivation et suppression."""

    permission_classes = [IsSuperUser]
    serializer_class = UserSerializer
    queryset = User.objects.select_related("airtracker_profile").order_by("username", "id")

    def _manageable_user(self) -> User:
        user = self.get_object()
        if user.is_superuser:
            raise PermissionDenied("Les comptes administrateur ne se modifient pas ici.")
        return user

    def _with_password(self, user: User, password: str, code: int) -> Response:
        """Seules réponses portant un mot de passe provisoire : il n'est pas conservé."""
        payload: dict[str, Any] = {
            "user": UserSerializer(user).data,
            "temporary_password": password,
        }
        return Response(payload, status=code, headers={"Cache-Control": "no-store"})

    def create(self, request: Request) -> Response:
        serializer = UserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, password = accounts.create_user(**serializer.validated_data, by=request.user)
        return self._with_password(user, password, status.HTTP_201_CREATED)

    def partial_update(self, request: Request, pk: str | None = None) -> Response:
        user = self._manageable_user()
        serializer = UserStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        accounts.set_active(user, serializer.validated_data["is_active"], by=request.user)
        return Response(UserSerializer(user).data)

    def destroy(self, request: Request, pk: str | None = None) -> Response:
        accounts.delete_user(self._manageable_user(), by=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request: Request, pk: str | None = None) -> Response:
        user = self._manageable_user()
        password = accounts.reset_password(user, by=request.user)
        return self._with_password(user, password, status.HTTP_200_OK)
