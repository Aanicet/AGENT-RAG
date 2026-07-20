import uuid

from fastapi import APIRouter, Depends, Query, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.document import DocumentStatus
from app.models.user import User
from app.repositories.document_repository import DocumentRepository
from app.schemas.document import DocumentListResponse, DocumentOut, DocumentSearchResult
from app.services.document_service import DocumentService
from app.services.indexing_service import IndexingService

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentOut, status_code=201, summary="Upload and index a document")
async def upload_document(
    file: UploadFile,
    author: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentOut:
    content = await file.read()
    document = DocumentService(db).upload_and_index(file, content, uploaded_by=user, author=author)
    return document


@router.get("", response_model=DocumentListResponse, summary="List documents")
def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: DocumentStatus | None = None,
    mine_only: bool = False,
    search: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentListResponse:
    repo = DocumentRepository(db)
    items, total = repo.list_all(
        page=page,
        page_size=page_size,
        status=status,
        uploaded_by_id=user.id if mine_only else None,
        search=search,
    )
    return DocumentListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{document_id}", response_model=DocumentOut, summary="Get document metadata")
def get_document(document_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> DocumentOut:
    return DocumentService(db).get_or_404(document_id)


@router.get("/{document_id}/preview", response_class=PlainTextResponse, summary="Preview extracted text")
def preview_document(document_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> str:
    return DocumentService(db).preview(document_id)


@router.get("/{document_id}/download", summary="Download the original file")
def download_document(document_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    path, original_filename = DocumentService(db).file_path_for_download(document_id)
    return FileResponse(path=path, filename=original_filename)


@router.post("/{document_id}/reindex", response_model=DocumentOut, summary="Re-run indexing for a document")
def reindex_document(document_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> DocumentOut:
    service = DocumentService(db)
    document = service.get_or_404(document_id)
    service.ensure_can_modify(document, user)
    return service.reindex(document_id)


@router.delete("/{document_id}", status_code=204, summary="Delete a document")
def delete_document(document_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    DocumentService(db).delete(document_id, user)


@router.get("/search/semantic", response_model=list[DocumentSearchResult], summary="Semantic search across documents")
def semantic_search(
    q: str = Query(..., min_length=1),
    top_k: int = Query(5, ge=1, le=20),
    document_id: uuid.UUID | None = None,
    author: str | None = None,
    user: User = Depends(get_current_user),
) -> list[DocumentSearchResult]:
    indexer = IndexingService()
    hits = indexer.query(
        query_text=q,
        top_k=top_k,
        document_ids=[document_id] if document_id else None,
        author=author,
    )
    return [
        DocumentSearchResult(
            document_id=uuid.UUID(hit["metadata"]["document_id"]),
            filename=hit["metadata"]["filename"],
            chunk_text=hit["text"],
            page=hit["page"],
            relevance_score=round(hit["relevance_score"], 4),
        )
        for hit in hits
    ]
