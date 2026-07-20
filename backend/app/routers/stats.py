from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_admin
from app.db.session import get_db
from app.models.document import Document
from app.models.user import User
from app.repositories.chat_repository import ChatRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.user_repository import UserRepository
from app.schemas.document import DocumentOut

router = APIRouter(prefix="/stats", tags=["Dashboard"])


@router.get("/overview", summary="Aggregate dashboard statistics (admin only)")
def overview(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)) -> dict:
    doc_repo = DocumentRepository(db)
    user_repo = UserRepository(db)
    chat_repo = ChatRepository(db)

    total_documents = db.execute(select(func.count()).select_from(Document)).scalar_one()
    total_users = db.execute(select(func.count()).select_from(User)).scalar_one()

    return {
        "total_documents": total_documents,
        "total_users": total_users,
        "total_questions": chat_repo.count_messages(),
        "average_response_time_ms": chat_repo.average_response_time_ms(),
        "total_cost_usd": chat_repo.total_cost_usd(),
        "most_used_documents": [DocumentOut.model_validate(d) for d in doc_repo.most_used(limit=5)],
    }
