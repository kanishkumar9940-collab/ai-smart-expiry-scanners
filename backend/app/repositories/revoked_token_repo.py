from datetime import UTC, datetime

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models.revoked_access_token import RevokedAccessToken


class RevokedTokenRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def contains(self, token_id: str) -> bool:
        return self.db.get(RevokedAccessToken, token_id) is not None

    def revoke(self, token_id: str, expires_at: datetime) -> None:
        now = int(datetime.now(UTC).timestamp())
        self.db.execute(
            delete(RevokedAccessToken).where(RevokedAccessToken.expires_at <= now)
        )
        if self.db.get(RevokedAccessToken, token_id) is None:
            self.db.add(
                RevokedAccessToken(
                    token_id=token_id,
                    expires_at=int(expires_at.timestamp()),
                )
            )
        self.db.commit()
