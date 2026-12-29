import asyncio
from uuid import uuid4

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.core.upload_limits import UploadBodyLimitMiddleware


def test_password_hash_and_verify():
    password_hash = hash_password("password123")
    assert password_hash != "password123"
    assert verify_password("password123", password_hash)
    assert not verify_password("wrong-password", password_hash)


def test_access_token_round_trip():
    user_id = uuid4()
    token = create_access_token(user_id)
    assert decode_access_token(token) == user_id


def test_health_endpoints(client):
    assert client.get("/api/v1/health").json() == {"status": "ok", "ready": True}
    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "database": "ok"}


def test_untrusted_host_is_rejected(client):
    response = client.get("/api/v1/health", headers={"Host": "attacker.example"})

    assert response.status_code == 400


def test_upload_body_middleware_bounds_chunked_requests_without_content_length():
    response_messages = []
    app_called = False

    async def app(_scope, _receive, _send):
        nonlocal app_called
        app_called = True

    async def receive():
        return {
            "type": "http.request",
            "body": b"x" * 1025,
            "more_body": False,
        }

    async def send(message):
        response_messages.append(message)

    middleware = UploadBodyLimitMiddleware(app, max_bytes=1024)
    asyncio.run(
        middleware(
            {
                "type": "http",
                "method": "POST",
                "path": "/api/v1/scans/analyze",
                "headers": [],
            },
            receive,
            send,
        )
    )

    assert not app_called
    assert response_messages[0]["status"] == 413
    assert b"UPLOAD_TOO_LARGE" in response_messages[1]["body"]
