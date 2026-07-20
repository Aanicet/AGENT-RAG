import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.chat import Conversation, Message


class ChatRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_conversation(self, conversation_id: uuid.UUID) -> Conversation | None:
        stmt = (
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .options(selectinload(Conversation.messages))
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_conversations(self, user_id: uuid.UUID, favorites_only: bool = False) -> list[Conversation]:
        stmt = select(Conversation).where(Conversation.user_id == user_id)
        if favorites_only:
            stmt = stmt.where(Conversation.is_favorite.is_(True))
        stmt = stmt.order_by(Conversation.updated_at.desc())
        return list(self.db.execute(stmt).scalars().all())

    def create_conversation(self, conversation: Conversation) -> Conversation:
        self.db.add(conversation)
        self.db.commit()
        self.db.refresh(conversation)
        return conversation

    def update_conversation(self, conversation: Conversation) -> Conversation:
        self.db.commit()
        self.db.refresh(conversation)
        return conversation

    def delete_conversation(self, conversation: Conversation) -> None:
        self.db.delete(conversation)
        self.db.commit()

    def add_message(self, message: Message) -> Message:
        self.db.add(message)
        self.db.commit()
        self.db.refresh(message)
        return message

    def count_messages(self) -> int:
        return self.db.execute(select(func.count()).select_from(Message)).scalar_one()

    def average_response_time_ms(self) -> float | None:
        stmt = select(func.avg(Message.response_time_ms)).where(Message.response_time_ms.is_not(None))
        result = self.db.execute(stmt).scalar_one()
        return float(result) if result is not None else None

    def total_cost_usd(self) -> float:
        stmt = select(func.coalesce(func.sum(Message.cost_usd), 0.0))
        return float(self.db.execute(stmt).scalar_one())
