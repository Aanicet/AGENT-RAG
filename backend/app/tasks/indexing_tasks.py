import uuid

from app.core.celery_app import celery_app
from app.core.logging import logger
from app.db.session import SessionLocal
from app.services.document_service import DocumentService


@celery_app.task(name="index_document", bind=True, max_retries=2, default_retry_delay=10)
def index_document_task(self, document_id: str) -> None:
    db = SessionLocal()
    try:
        service = DocumentService(db)
        document = service.repo.get_by_id(uuid.UUID(document_id))
        if document is None:
            logger.error("index_document_task: document {} not found", document_id)
            return
        service.run_indexing(document)
    finally:
        db.close()
