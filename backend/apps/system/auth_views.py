"""Endpoints d'authentification par session Django."""

from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from rest_framework import serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.system.accounts import change_own_password, must_change_password


class CredentialsSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(trim_whitespace=False, write_only=True)
    remember_me = serializers.BooleanField(default=False, write_only=True)


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(trim_whitespace=False, write_only=True)
    new_password = serializers.CharField(trim_whitespace=False, write_only=True, max_length=128)

    def validate_current_password(self, value: str) -> str:
        if not self.context["user"].check_password(value):
            raise serializers.ValidationError("Mot de passe actuel incorrect.")
        return value

    def validate(self, attrs: dict) -> dict:
        new_password = attrs["new_password"]
        if new_password == attrs["current_password"]:
            raise serializers.ValidationError(
                {"new_password": ["Choisissez un mot de passe différent de l'actuel."]}
            )
        try:
            validate_password(new_password, self.context["user"])
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)}) from exc
        return attrs


class CsrfTokenView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        return Response({"csrf_token": get_token(request)})


class SessionView(APIView):
    # La session doit être lue pour indiquer l'état de connexion ; AllowAny garde
    # l'endpoint public. Pas de contrôle CSRF sur un GET.
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        authenticated = request.user.is_authenticated
        return Response(
            {
                "authenticated": authenticated,
                "username": request.user.get_username() if authenticated else None,
                "is_superuser": bool(authenticated and request.user.is_superuser),
                "must_change_password": authenticated and must_change_password(request.user),
                "csrf_token": get_token(request),
            }
        )


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request: Request) -> Response:
        serializer = CredentialsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request,
            username=serializer.validated_data["username"],
            password=serializer.validated_data["password"],
        )
        if user is None:
            return Response(
                {"detail": "Nom d'utilisateur ou mot de passe incorrect."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        login(request, user)
        # Sans « rester connecté », le cookie de session expire à la fermeture
        # du navigateur. Sinon, il persiste SESSION_COOKIE_AGE secondes.
        request.session.set_expiry(None if serializer.validated_data["remember_me"] else 0)
        get_token(request)
        return Response(
            {
                "authenticated": True,
                "username": user.get_username(),
                "is_superuser": user.is_superuser,
                "must_change_password": must_change_password(user),
            }
        )


class LogoutView(APIView):
    def post(self, request: Request) -> Response:
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(sensitive_post_parameters("current_password", "new_password"), name="dispatch")
class PasswordChangeView(APIView):
    """Changement de son propre mot de passe."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password"

    def post(self, request: Request) -> Response:
        serializer = PasswordChangeSerializer(data=request.data, context={"user": request.user})
        serializer.is_valid(raise_exception=True)
        change_own_password(request.user, serializer.validated_data["new_password"])
        # La session en cours reste ouverte ; les autres sont fermées.
        update_session_auth_hash(request, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
