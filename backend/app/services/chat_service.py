import uuid

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.models.chat import Conversation, Message, MessageRole
from app.models.user import User, UserRole
from app.repositories.chat_repository import ChatRepository
from app.schemas.chat import ChatResponse
from app.services.llm.base import LLMMessage
from app.services.rag_service import RAGService


def _auto_title(message: str, max_len: int = 60) -> str:
    cleaned = " ".join(message.split())
    return cleaned[:max_len] + ("…" if len(cleaned) > max_len else "")


class ChatService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ChatRepository(db)
        self.rag = RAGService()

    def _ensure_owner(self, conversation: Conversation, user: User) -> None:
        if conversation.user_id != user.id and user.role != UserRole.ADMIN:
            raise PermissionDeniedError("You do not have access to this conversation")

    def get_conversation_or_404(self, conversation_id: uuid.UUID, user: User) -> Conversation:
        conversation = self.repo.get_conversation(conversation_id)
        if conversation is None:
            raise NotFoundError("Conversation not found")
        self._ensure_owner(conversation, user)
        return conversation

    def list_conversations(self, user: User, favorites_only: bool = False) -> list[Conversation]:
        return self.repo.list_conversations(user.id, favorites_only=favorites_only)

    def delete_conversation(self, conversation_id: uuid.UUID, user: User) -> None:
        conversation = self.get_conversation_or_404(conversation_id, user)
        self.repo.delete_conversation(conversation)

    def toggle_favorite(self, conversation_id: uuid.UUID, user: User, is_favorite: bool) -> Conversation:
        conversation = self.get_conversation_or_404(conversation_id, user)
        conversation.is_favorite = is_favorite
        return self.repo.update_conversation(conversation)

    def rename(self, conversation_id: uuid.UUID, user: User, title: str) -> Conversation:
        conversation = self.get_conversation_or_404(conversation_id, user)
        conversation.title = title
        return self.repo.update_conversation(conversation)

    def ask(
        self,
        user: User,
        message: str,
        conversation_id: uuid.UUID | None,
        model: str | None,
        top_k: int | None,
        document_ids: list[uuid.UUID] | None,
    ) -> ChatResponse:
        model = model or settings.default_llm_model

        existing_conversation = (
            self.get_conversation_or_404(conversation_id, user) if conversation_id is not None else None
        )

        history = [
            LLMMessage(role=m.role.value, content=m.content)
            for m in (existing_conversation.messages[-10:] if existing_conversation else [])
        ]

        # Run the LLM call before persisting anything — a failed call (bad
        # API key, rate limit, provider outage) must not leave behind an
        # empty conversation or a user message with no reply.
        response, citations, elapsed_ms = self.rag.answer(
            query=message,
            conversation_history=history,
            model=model,
            top_k=top_k,
            document_ids=document_ids,
        )

        if existing_conversation is not None:
            conversation = existing_conversation
        else:
            conversation = self.repo.create_conversation(
                Conversation(id=uuid.uuid4(), user_id=user.id, title=_auto_title(message), model=model)
            )

        self.repo.add_message(
            Message(
                id=uuid.uuid4(),
                conversation_id=conversation.id,
                role=MessageRole.USER,
                content=message,
            )
        )

        assistant_message = self.repo.add_message(
            Message(
                id=uuid.uuid4(),
                conversation_id=conversation.id,
                role=MessageRole.ASSISTANT,
                content=response.content,
                sources=[c.model_dump(mode="json") for c in citations],
                input_tokens=response.input_tokens,
                output_tokens=response.output_tokens,
                cost_usd=response.cost_usd,
                response_time_ms=elapsed_ms,
            )
        )

        conversation.updated_at = assistant_message.created_at
        self.repo.update_conversation(conversation)

        return ChatResponse(
            conversation_id=conversation.id,
            message_id=assistant_message.id,
            content=response.content,
            sources=citations,
            model=response.model,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            cost_usd=response.cost_usd,
            response_time_ms=elapsed_ms,
        )
