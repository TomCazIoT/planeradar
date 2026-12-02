"""Endpoints d'authentification par session Django."""

from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView


class CredentialsSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(trim_whitespace=False, write_only=True)
    remember_me = serializers.BooleanField(default=False, write_only=True)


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
            }
        )


class LogoutView(APIView):
    def post(self, request: Request) -> Response:
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)
