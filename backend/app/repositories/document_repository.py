import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.document import Document, DocumentStatus


class DocumentRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, document_id: uuid.UUID) -> Document | None:
        return self.db.get(Document, document_id)

    def get_by_filename(self, original_filename: str) -> Document | None:
        stmt = (
            select(Document)
            .where(Document.original_filename == original_filename)
            .where(Document.parent_document_id.is_(None))
            .order_by(Document.version.desc())
        )
        return self.db.execute(stmt).scalars().first()

    def list_all(
        self,
        page: int = 1,
        page_size: int = 20,
        status: DocumentStatus | None = None,
        uploaded_by_id: uuid.UUID | None = None,
        search: str | None = None,
    ) -> tuple[list[Document], int]:
        stmt = select(Document)
        count_stmt = select(func.count()).select_from(Document)

        if status is not None:
            stmt = stmt.where(Document.status == status)
            count_stmt = count_stmt.where(Document.status == status)
        if uploaded_by_id is not None:
            stmt = stmt.where(Document.uploaded_by_id == uploaded_by_id)
            count_stmt = count_stmt.where(Document.uploaded_by_id == uploaded_by_id)
        if search:
            like_pattern = f"%{search}%"
            stmt = stmt.where(Document.original_filename.ilike(like_pattern))
            count_stmt = count_stmt.where(Document.original_filename.ilike(like_pattern))

        total = self.db.execute(count_stmt).scalar_one()
        stmt = stmt.order_by(Document.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        items = list(self.db.execute(stmt).scalars().all())
        return items, total

    def count_all(self) -> int:
        return self.db.execute(select(func.count()).select_from(Document)).scalar_one()

    def create(self, document: Document) -> Document:
        self.db.add(document)
        self.db.commit()
        self.db.refresh(document)
        return document

    def update(self, document: Document) -> Document:
        self.db.commit()
        self.db.refresh(document)
        return document

    def delete(self, document: Document) -> None:
        self.db.delete(document)
        self.db.commit()

    def most_used(self, limit: int = 5) -> list[Document]:
        stmt = select(Document).order_by(Document.chunk_count.desc()).limit(limit)
        return list(self.db.execute(stmt).scalars().all())
