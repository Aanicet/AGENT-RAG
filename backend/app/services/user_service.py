import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import AlreadyExistsError, NotFoundError
from app.core.security import hash_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate, UserUpdate


class UserService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = UserRepository(db)

    def get_or_404(self, user_id: uuid.UUID) -> User:
        user = self.repo.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found")
        return user

    def list_users(self, page: int = 1, page_size: int = 50) -> tuple[list[User], int]:
        return self.repo.list_all(page=page, page_size=page_size)

    def create_user(self, payload: UserCreate) -> User:
        if self.repo.get_by_email(payload.email) is not None:
            raise AlreadyExistsError("A user with this email already exists")

        user = User(
            id=uuid.uuid4(),
            email=payload.email,
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            role=payload.role,
        )
        return self.repo.create(user)

    def update_user(self, user_id: uuid.UUID, payload: UserUpdate) -> User:
        user = self.get_or_404(user_id)
        if payload.full_name is not None:
            user.full_name = payload.full_name
        if payload.role is not None:
            user.role = payload.role
        if payload.is_active is not None:
            user.is_active = payload.is_active
        return self.repo.update(user)

    def reset_password(self, user_id: uuid.UUID, new_password: str) -> User:
        user = self.get_or_404(user_id)
        user.hashed_password = hash_password(new_password)
        return self.repo.update(user)

    def delete_user(self, user_id: uuid.UUID) -> None:
        user = self.get_or_404(user_id)
        self.repo.delete(user)

    def login_history(self, user_id: uuid.UUID, limit: int = 50) -> list:
        return self.repo.list_login_logs(user_id, limit=limit)
