from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt

from app.core.config import settings
from app.core.security import create_access_token


def _origin_headers(csrf_token: str | None = None) -> dict[str, str]:
    headers = {"Origin": settings.cors_origin}
    if csrf_token:
        headers["X-CSRF-Token"] = csrf_token
    return headers


def test_register_and_login_issue_http_only_cookie_without_exposing_jwt(client):
    registration = client.post(
        "/api/v1/auth/register",
        headers=_origin_headers(),
        json={"email": "person@example.com", "password": "password123"},
    )

    assert registration.status_code == 200
    register_body = registration.json()
    assert "access_token" not in register_body
    assert register_body["user"]["email"] == "person@example.com"
    assert register_body["csrf_token"]
    auth_cookie = next(
        cookie
        for cookie in registration.headers.get_list("set-cookie")
        if cookie.startswith(f"{settings.auth_cookie_name}=")
    )
    assert "httponly" in auth_cookie.lower()
    assert "path=/api/v1" in auth_cookie.lower()
    assert "samesite=lax" in auth_cookie.lower()
    assert registration.headers["cache-control"] == "no-store"

    session = client.get("/api/v1/auth/session")
    assert session.status_code == 200
    assert session.json()["user"] == register_body["user"]
    assert session.json()["csrf_token"] == register_body["csrf_token"]
    assert client.get("/api/v1/dashboard/summary").status_code == 200

    login = client.post(
        "/api/v1/auth/login",
        headers=_origin_headers(),
        json={"email": "person@example.com", "password": "password123"},
    )
    assert login.status_code == 200
    assert "access_token" not in login.json()
    assert login.json()["user"] == register_body["user"]
    assert any(
        cookie.startswith(f"{settings.auth_cookie_name}=")
        and "httponly" in cookie.lower()
        for cookie in login.headers.get_list("set-cookie")
    )


def test_registration_is_rate_limited(client):
    for index in range(5):
        response = client.post(
            "/api/v1/auth/register",
            headers=_origin_headers(),
            json={"email": f"limited-{index}@example.com", "password": "password123"},
        )
        assert response.status_code == 200

    limited = client.post(
        "/api/v1/auth/register",
        headers=_origin_headers(),
        json={"email": "limited-5@example.com", "password": "password123"},
    )
    assert limited.status_code == 429


def test_bad_login_and_cross_origin_login_are_rejected(client):
    missing_user = client.post(
        "/api/v1/auth/login",
        headers=_origin_headers(),
        json={"email": "missing@example.com", "password": "password123"},
    )
    cross_origin = client.post(
        "/api/v1/auth/login",
        headers={"Origin": "https://attacker.example"},
        json={"email": "missing@example.com", "password": "password123"},
    )

    assert missing_user.status_code == 401
    assert missing_user.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert cross_origin.status_code == 403
    assert cross_origin.json()["error"]["code"] == "CSRF_FAILED"


def test_production_cookie_flags_support_cross_site_https(client, monkeypatch):
    monkeypatch.setattr(settings, "auth_cookie_secure", True)
    monkeypatch.setattr(settings, "auth_cookie_samesite", "none")

    response = client.post(
        "/api/v1/auth/register",
        headers=_origin_headers(),
        json={"email": "secure-cookie@example.com", "password": "password123"},
    )

    assert response.status_code == 200
    cookies = response.headers.get_list("set-cookie")
    auth_cookie = next(
        cookie
        for cookie in cookies
        if cookie.startswith(f"{settings.auth_cookie_name}=")
    )
    csrf_cookie = next(
        cookie
        for cookie in cookies
        if cookie.startswith(f"{settings.csrf_cookie_name}=")
    )
    for cookie in (auth_cookie, csrf_cookie):
        assert "secure" in cookie.lower()
        assert "httponly" in cookie.lower()
        assert "samesite=none" in cookie.lower()


def test_cookie_authenticated_mutations_require_csrf(client):
    registration = client.post(
        "/api/v1/auth/register",
        headers=_origin_headers(),
        json={"email": "csrf@example.com", "password": "password123"},
    )
    payload = {
        "invoice_fingerprint": "a" * 64,
        "items": [
            {
                "product_name": "Cereal",
                "category": "food",
                "expiry_date": "2027-01-01",
                "date_source": "printed",
            }
        ],
    }

    rejected = client.post(
        "/api/v1/scans/import",
        headers={"Origin": settings.cors_origin},
        json=payload,
    )
    cross_origin = client.post(
        "/api/v1/scans/import",
        headers={
            "Origin": "https://attacker.example",
            "X-CSRF-Token": registration.json()["csrf_token"],
        },
        json=payload,
    )
    saved = client.post(
        "/api/v1/scans/import",
        headers=_origin_headers(registration.json()["csrf_token"]),
        json=payload,
    )

    assert rejected.status_code == 403
    assert rejected.json()["error"]["code"] == "CSRF_FAILED"
    assert cross_origin.status_code == 403
    assert cross_origin.json()["error"]["code"] == "CSRF_FAILED"
    assert saved.status_code == 200
    assert saved.json()["inserted"] == 1


def test_logout_clears_cookies_and_revokes_the_jwt(client):
    registration = client.post(
        "/api/v1/auth/register",
        headers=_origin_headers(),
        json={"email": "logout@example.com", "password": "password123"},
    )
    token = client.cookies.get(settings.auth_cookie_name)
    assert token

    logout = client.post(
        "/api/v1/auth/logout",
        headers=_origin_headers(registration.json()["csrf_token"]),
    )
    assert logout.status_code == 200
    assert logout.json() == {"logged_out": True}
    assert client.cookies.get(settings.auth_cookie_name) is None
    assert client.get("/api/v1/dashboard/summary").status_code == 401

    client.cookies.set(settings.auth_cookie_name, token, path="/api/v1")
    replay = client.get("/api/v1/auth/session")
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "UNAUTHORIZED"


def test_logout_revokes_bearer_token(client):
    client.post(
        "/api/v1/auth/register",
        headers=_origin_headers(),
        json={"email": "bearer-logout@example.com", "password": "password123"},
    )
    token = client.cookies.get(settings.auth_cookie_name)
    assert token
    client.cookies.clear()
    bearer_headers = {"Authorization": f"Bearer {token}"}

    session = client.get("/api/v1/auth/session", headers=bearer_headers)
    assert session.status_code == 200

    logout = client.post(
        "/api/v1/auth/logout",
        headers={**_origin_headers(), **bearer_headers},
    )
    assert logout.status_code == 200
    assert logout.json() == {"logged_out": True}

    replay = client.get("/api/v1/auth/session", headers=bearer_headers)
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "UNAUTHORIZED"


def test_expired_cookie_session_is_rejected(client):
    expired_token = jwt.encode(
        {
            "sub": str(uuid4()),
            "iat": datetime.now(UTC) - timedelta(minutes=31),
            "exp": datetime.now(UTC) - timedelta(minutes=1),
            "jti": str(uuid4()),
        },
        settings.jwt_secret,
        algorithm="HS256",
    )
    client.cookies.set(settings.auth_cookie_name, expired_token, path="/api/v1")

    response = client.get("/api/v1/auth/session")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_credentialed_cors_uses_the_configured_origin(client):
    response = client.options(
        "/api/v1/products",
        headers={
            "Origin": settings.cors_origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-csrf-token",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == settings.cors_origin
    assert response.headers["access-control-allow-credentials"] == "true"
    assert response.headers["access-control-allow-origin"] != "*"


def test_access_token_has_revocable_id_and_configured_expiry():
    token = create_access_token(uuid4())
    payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])

    assert payload["jti"]
    assert payload["exp"] - payload["iat"] == settings.access_token_expire_minutes * 60
