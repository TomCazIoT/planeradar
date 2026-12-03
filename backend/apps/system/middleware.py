"""Obligation de changer un mot de passe provisoire."""

from collections.abc import Callable

from django.http import HttpRequest, HttpResponse, JsonResponse

from apps.system.accounts import must_change_password

PASSWORD_CHANGE_CODE = "password_change_required"
# Seules routes ouvertes à un compte qui doit changer son mot de passe.
ALLOWED_PATHS = frozenset(
    {
        "/api/auth/session/",
        "/api/auth/csrf/",
        "/api/auth/login/",
        "/api/auth/logout/",
        "/api/auth/password/",
        "/api/health/",
    }
)


class PasswordChangeRequiredMiddleware:
    """Bloque l'API tant que le mot de passe provisoire n'est pas remplacé.

    Un middleware plutôt qu'une permission : une vue qui redéfinit
    ``permission_classes`` ne peut pas y échapper.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        path = request.path_info
        if (
            path.startswith("/api/")
            and path not in ALLOWED_PATHS
            and request.user.is_authenticated
            and must_change_password(request.user)
        ):
            return JsonResponse(
                {
                    "detail": "Changez votre mot de passe provisoire pour continuer.",
                    "code": PASSWORD_CHANGE_CODE,
                },
                status=403,
            )
        return self.get_response(request)
