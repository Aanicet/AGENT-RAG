import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.core.logging import logger
from app.models.document import Document, DocumentStatus
from app.models.user import User, UserRole
from app.repositories.document_repository import DocumentRepository
from app.services.document_parser import parse_document
from app.services.indexing_service import IndexingService, detect_language
from app.utils.file_utils import delete_file, save_upload, validate_extension


class DocumentService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = DocumentRepository(db)
        self.indexer = IndexingService()

    def upload_and_index(self, upload: UploadFile, content: bytes, uploaded_by: User, author: str | None = None) -> Document:
        ext = validate_extension(upload.filename or "")
        stored_filename, absolute_path = save_upload(upload, content)

        existing = self.repo.get_by_filename(upload.filename or stored_filename)
        version = 1
        parent_id = None
        if existing is not None:
            version = existing.version + 1
            parent_id = existing.id

        document = Document(
            id=uuid.uuid4(),
            filename=stored_filename,
            original_filename=upload.filename or stored_filename,
            file_path=absolute_path,
            file_type=ext,
            file_size=len(content),
            status=DocumentStatus.PENDING,
            version=version,
            parent_document_id=parent_id,
            author=author,
            uploaded_by_id=uploaded_by.id,
        )
        document = self.repo.create(document)

        self.enqueue_indexing(document)
        return document

    def enqueue_indexing(self, document: Document) -> None:
        from app.tasks.indexing_tasks import index_document_task

        index_document_task.delay(str(document.id))

    def run_indexing(self, document: Document) -> None:
        document.status = DocumentStatus.INDEXING
        self.repo.update(document)

        try:
            pages = parse_document(document.file_path, document.file_type)
            full_sample = "\n".join(p.text for p in pages[:3])
            document.language = detect_language(full_sample)

            chunk_count = self.indexer.index_document(document, pages)

            document.chunk_count = chunk_count
            document.status = DocumentStatus.INDEXED
            document.error_message = None
            document.indexed_at = datetime.now(timezone.utc)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Indexing failed for document {}", document.id)
            document.status = DocumentStatus.FAILED
            document.error_message = str(exc)[:2000]
        finally:
            self.repo.update(document)

    def reindex(self, document_id: uuid.UUID) -> Document:
        document = self.get_or_404(document_id)
        self.enqueue_indexing(document)
        return document

    def get_or_404(self, document_id: uuid.UUID) -> Document:
        document = self.repo.get_by_id(document_id)
        if document is None:
            raise NotFoundError("Document not found")
        return document

    def ensure_can_modify(self, document: Document, user: User) -> None:
        if user.role != UserRole.ADMIN and document.uploaded_by_id != user.id:
            raise PermissionDeniedError("You can only modify your own documents")

    def delete(self, document_id: uuid.UUID, user: User) -> None:
        document = self.get_or_404(document_id)
        self.ensure_can_modify(document, user)

        self.indexer.delete_document(document.id)
        delete_file(document.file_path)
        self.repo.delete(document)

    def preview(self, document_id: uuid.UUID, max_chars: int = 3000) -> str:
        document = self.get_or_404(document_id)
        pages = parse_document(document.file_path, document.file_type)
        combined = "\n\n".join(p.text for p in pages)
        return combined[:max_chars]

    def file_path_for_download(self, document_id: uuid.UUID) -> tuple[Path, str]:
        document = self.get_or_404(document_id)
        return Path(document.file_path), document.original_filename
