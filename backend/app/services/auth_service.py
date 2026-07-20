import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import InactiveUserError, InvalidCredentialsError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.core.security import TokenError
from app.models.login_log import LoginLog
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenPair


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = UserRepository(db)

    def authenticate(self, email: str, password: str, ip_address: str | None, user_agent: str | None) -> TokenPair:
        user = self.repo.get_by_email(email)

        success = user is not None and verify_password(password, user.hashed_password)

        if user is not None:
            self.repo.add_login_log(
                LoginLog(user_id=user.id, ip_address=ip_address, user_agent=user_agent, success=success)
            )

        if user is None or not success:
            raise InvalidCredentialsError("Incorrect email or password")

        if not user.is_active:
            raise InactiveUserError()

        return TokenPair(
            access_token=create_access_token(str(user.id), user.role.value),
            refresh_token=create_refresh_token(str(user.id)),
        )

    def refresh(self, refresh_token: str) -> str:
        try:
            payload = decode_token(refresh_token, expected_type="refresh")
        except TokenError as exc:
            raise InvalidCredentialsError(str(exc)) from exc

        user = self.repo.get_by_id(uuid.UUID(payload["sub"]))
        if user is None or not user.is_active:
            raise InvalidCredentialsError("User not found or inactive")

        return create_access_token(str(user.id), user.role.value)

    def get_user_from_access_token(self, token: str) -> User:
        try:
            payload = decode_token(token, expected_type="access")
        except TokenError as exc:
            raise InvalidCredentialsError(str(exc)) from exc

        user = self.repo.get_by_id(uuid.UUID(payload["sub"]))
        if user is None:
            raise InvalidCredentialsError("User not found")
        if not user.is_active:
            raise InactiveUserError()
        return user
