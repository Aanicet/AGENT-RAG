import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.document import DocumentStatus


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    original_filename: str
    file_type: str
    file_size: int
    status: DocumentStatus
    error_message: str | None
    version: int
    parent_document_id: uuid.UUID | None
    author: str | None
    language: str | None
    chunk_count: int
    uploaded_by_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    indexed_at: datetime | None


class DocumentListResponse(BaseModel):
    items: list[DocumentOut]
    total: int
    page: int
    page_size: int


class DocumentSearchResult(BaseModel):
    document_id: uuid.UUID
    filename: str
    chunk_text: str
    page: int | None
    relevance_score: float
