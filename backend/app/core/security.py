from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import settings

_ph = PasswordHasher()


@dataclass(frozen=True)
class AccessTokenClaims:
    user_id: UUID
    token_id: str | None
    expires_at: datetime


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def create_access_token(user_id: UUID) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
        "jti": str(uuid4()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token_claims(token: str) -> AccessTokenClaims:
    payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    return AccessTokenClaims(
        user_id=UUID(payload["sub"]),
        token_id=payload.get("jti"),
        expires_at=datetime.fromtimestamp(payload["exp"], UTC),
    )


def decode_access_token(token: str) -> UUID:
    return decode_access_token_claims(token).user_id

