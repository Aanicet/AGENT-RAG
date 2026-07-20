import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.login_log import LoginLog
from app.models.user import User


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email)
        return self.db.execute(stmt).scalar_one_or_none()

    def list_all(self, page: int = 1, page_size: int = 50) -> tuple[list[User], int]:
        total = self.db.execute(select(func.count()).select_from(User)).scalar_one()
        stmt = select(User).order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        items = list(self.db.execute(stmt).scalars().all())
        return items, total

    def count_all(self) -> int:
        return self.db.execute(select(func.count()).select_from(User)).scalar_one()

    def create(self, user: User) -> User:
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def update(self, user: User) -> User:
        self.db.commit()
        self.db.refresh(user)
        return user

    def delete(self, user: User) -> None:
        self.db.delete(user)
        self.db.commit()

    def add_login_log(self, log: LoginLog) -> LoginLog:
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def list_login_logs(self, user_id: uuid.UUID, limit: int = 50) -> list[LoginLog]:
        stmt = (
            select(LoginLog)
            .where(LoginLog.user_id == user_id)
            .order_by(LoginLog.created_at.desc())
            .limit(limit)
        )
        return list(self.db.execute(stmt).scalars().all())
