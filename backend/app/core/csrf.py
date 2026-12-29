import hmac

from fastapi import Request

from app.core.config import settings
from app.core.errors import AppError


def require_same_origin(request: Request) -> None:
    if request.headers.get("origin") != settings.cors_origin:
        raise AppError("CSRF_FAILED", "Request origin is not allowed", 403)


def require_csrf(request: Request) -> None:
    require_same_origin(request)
    cookie_token = request.cookies.get(settings.csrf_cookie_name)
    header_token = request.headers.get("X-CSRF-Token")
    if (
        not cookie_token
        or not header_token
        or not hmac.compare_digest(cookie_token, header_token)
    ):
        raise AppError("CSRF_FAILED", "CSRF token is missing or invalid", 403)
