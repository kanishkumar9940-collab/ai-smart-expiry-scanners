from datetime import datetime

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories.revoked_token_repo import RevokedTokenRepository
from app.repositories.user_repo import UserRepository


class AuthService:
    def __init__(self, db: Session) -> None:
        self.repo = UserRepository(db)

    def register(self, email: str, password: str) -> tuple[User, str]:
        if self.repo.get_by_email(email):
            raise AppError("EMAIL_EXISTS", "An account with this email already exists", 409)
        user = self.repo.create(email, hash_password(password))
        return user, create_access_token(user.id)

    def login(self, email: str, password: str) -> tuple[User, str]:
        user = self.repo.get_by_email(email)
        if user is None or not verify_password(password, user.password_hash):
            raise AppError("INVALID_CREDENTIALS", "Incorrect email or password", 401)
        return user, create_access_token(user.id)

    def revoke(self, token_id: str, expires_at: datetime) -> None:
        RevokedTokenRepository(self.repo.db).revoke(token_id, expires_at)

