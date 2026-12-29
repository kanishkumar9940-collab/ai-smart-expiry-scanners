import secrets

from fastapi import APIRouter, Depends, Request, Response
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.csrf import require_csrf, require_same_origin
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.core.security import decode_access_token_claims
from app.schemas.auth import AuthRequest, AuthSessionResponse, UserResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthSessionResponse)
@limiter.limit("5/minute")
def register(
    data: AuthRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    require_same_origin(request)
    user, token = AuthService(db).register(data.email, data.password)
    return _start_session(response, user, token)


@router.post("/login", response_model=AuthSessionResponse)
@limiter.limit("5/minute")
def login(
    request: Request,
    response: Response,
    data: AuthRequest,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    require_same_origin(request)
    user, token = AuthService(db).login(data.email, data.password)
    return _start_session(response, user, token)


@router.get("/session", response_model=AuthSessionResponse)
def session(
    request: Request,
    response: Response,
    user=Depends(get_current_user),
) -> AuthSessionResponse:
    csrf_token = request.cookies.get(settings.csrf_cookie_name)
    if not csrf_token:
        csrf_token = secrets.token_urlsafe(32)
        _set_cookie(response, settings.csrf_cookie_name, csrf_token, httponly=True)
    response.headers["Cache-Control"] = "no-store"
    return AuthSessionResponse(
        user=UserResponse(id=str(user.id), email=user.email),
        csrf_token=csrf_token,
    )


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    require_same_origin(request)
    tokens = {request.cookies.get(settings.auth_cookie_name)}
    authorization = request.headers.get("authorization", "")
    scheme, separator, bearer_token = authorization.partition(" ")
    if separator and scheme.lower() == "bearer":
        tokens.add(bearer_token.strip())

    if request.cookies.get(settings.auth_cookie_name):
        require_csrf(request)

    for token in tokens - {None, ""}:
        try:
            claims = decode_access_token_claims(token)
        except (InvalidTokenError, ValueError, KeyError):
            continue
        if claims.token_id:
            AuthService(db).revoke(claims.token_id, claims.expires_at)

    _clear_cookie(response, settings.auth_cookie_name)
    _clear_cookie(response, settings.csrf_cookie_name)
    response.headers["Cache-Control"] = "no-store"
    return {"logged_out": True}


def _start_session(response: Response, user, token: str) -> AuthSessionResponse:
    csrf_token = secrets.token_urlsafe(32)
    max_age = settings.access_token_expire_minutes * 60
    _set_cookie(response, settings.auth_cookie_name, token, max_age=max_age, httponly=True)
    _set_cookie(response, settings.csrf_cookie_name, csrf_token, max_age=max_age, httponly=True)
    response.headers["Cache-Control"] = "no-store"
    return AuthSessionResponse(
        user=UserResponse(id=str(user.id), email=user.email),
        csrf_token=csrf_token,
    )


def _set_cookie(
    response: Response,
    name: str,
    value: str,
    *,
    max_age: int | None = None,
    httponly: bool,
) -> None:
    response.set_cookie(
        key=name,
        value=value,
        max_age=max_age,
        path="/api/v1",
        secure=settings.auth_cookie_secure,
        httponly=httponly,
        samesite=settings.auth_cookie_samesite,
    )


def _clear_cookie(response: Response, name: str) -> None:
    response.delete_cookie(
        key=name,
        path="/api/v1",
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
    )

