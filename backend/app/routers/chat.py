import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationDetailOut,
    ConversationOut,
    ConversationUpdate,
)
from app.services.chat_service import ChatService
from app.services.export_service import build_docx, build_markdown, build_pdf, export_filename

router = APIRouter(prefix="/chat", tags=["Chat"])

_EXPORT_CONTENT_TYPES = {
    "markdown": "text/markdown; charset=utf-8",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
}


@router.post("", response_model=ChatResponse, summary="Ask a question (RAG over your document base)")
def ask(payload: ChatRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> ChatResponse:
    return ChatService(db).ask(
        user=user,
        message=payload.message,
        conversation_id=payload.conversation_id,
        model=payload.model,
        top_k=payload.top_k,
        document_ids=payload.document_ids,
    )


@router.get("/models", summary="List available LLM models")
def available_models(user: User = Depends(get_current_user)) -> list[str]:
    return settings.available_models


@router.get("/conversations", response_model=list[ConversationOut], summary="List my conversations")
def list_conversations(
    favorites_only: bool = Query(False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationOut]:
    return ChatService(db).list_conversations(user, favorites_only=favorites_only)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailOut,
    summary="Get a conversation with its full message history",
)
def get_conversation(
    conversation_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> ConversationDetailOut:
    return ChatService(db).get_conversation_or_404(conversation_id, user)


@router.patch(
    "/conversations/{conversation_id}",
    response_model=ConversationOut,
    summary="Rename a conversation or toggle favorite",
)
def update_conversation(
    conversation_id: uuid.UUID,
    payload: ConversationUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationOut:
    service = ChatService(db)
    conversation = service.get_conversation_or_404(conversation_id, user)
    if payload.title is not None:
        conversation = service.rename(conversation_id, user, payload.title)
    if payload.is_favorite is not None:
        conversation = service.toggle_favorite(conversation_id, user, payload.is_favorite)
    return conversation


@router.delete("/conversations/{conversation_id}", status_code=204, summary="Delete a conversation")
def delete_conversation(
    conversation_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> None:
    ChatService(db).delete_conversation(conversation_id, user)


@router.get(
    "/conversations/{conversation_id}/export",
    summary="Export a conversation as Markdown, Word, or PDF",
)
def export_conversation(
    conversation_id: uuid.UUID,
    format: Literal["markdown", "docx", "pdf"] = Query("markdown"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    conversation = ChatService(db).get_conversation_or_404(conversation_id, user)

    if format == "markdown":
        content: bytes = build_markdown(conversation).encode("utf-8")
        extension = "md"
    elif format == "docx":
        content = build_docx(conversation).getvalue()
        extension = "docx"
    else:
        content = build_pdf(conversation).getvalue()
        extension = "pdf"

    filename = export_filename(conversation, extension)
    return Response(
        content=content,
        media_type=_EXPORT_CONTENT_TYPES[format],
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
