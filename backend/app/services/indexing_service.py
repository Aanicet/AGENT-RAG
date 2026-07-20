import uuid
from datetime import datetime, timezone
from functools import lru_cache

import chromadb
from chromadb.utils import embedding_functions
from langdetect import LangDetectException, detect

from app.core.config import settings
from app.core.logging import logger
from app.models.document import Document
from app.services.document_parser import ParsedPage
from app.utils.text_splitter import split_text

NO_PAGE_SENTINEL = -1


@lru_cache(maxsize=1)
def _get_chroma_client() -> chromadb.ClientAPI:
    if settings.chroma_mode == "http":
        logger.info("Connecting to Chroma server at {}:{}", settings.chroma_host, settings.chroma_port)
        return chromadb.HttpClient(host=settings.chroma_host, port=settings.chroma_port)
    return chromadb.PersistentClient(path=settings.chroma_persist_dir)


@lru_cache(maxsize=1)
def _get_embedding_function() -> embedding_functions.EmbeddingFunction:
    return embedding_functions.SentenceTransformerEmbeddingFunction(model_name=settings.embedding_model)


def _get_collection():
    return _get_chroma_client().get_or_create_collection(
        name=settings.chroma_collection_name,
        embedding_function=_get_embedding_function(),
        metadata={"hnsw:space": "cosine"},
    )


def detect_language(sample_text: str) -> str | None:
    try:
        return detect(sample_text[:2000])
    except LangDetectException:
        return None


class IndexingService:
    def __init__(self):
        self._collection = _get_collection()

    def index_document(
        self,
        document: Document,
        pages: list[ParsedPage],
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
    ) -> int:
        chunk_size = chunk_size or settings.chunk_size
        chunk_overlap = chunk_overlap or settings.chunk_overlap

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict] = []

        chunk_index = 0
        for page in pages:
            for chunk in split_text(page.text, chunk_size, chunk_overlap):
                chunk_id = f"{document.id}_{chunk_index}"
                ids.append(chunk_id)
                documents.append(chunk)
                metadatas.append(
                    {
                        "document_id": str(document.id),
                        "filename": document.original_filename,
                        "author": document.author or "",
                        "language": document.language or "",
                        "page": page.page if page.page is not None else NO_PAGE_SENTINEL,
                        "chunk_index": chunk_index,
                        "uploaded_at": document.created_at.isoformat() if document.created_at else datetime.now(timezone.utc).isoformat(),
                        "version": document.version,
                    }
                )
                chunk_index += 1

        if ids:
            self._collection.add(ids=ids, documents=documents, metadatas=metadatas)

        logger.info("Indexed document {} ({} chunks)", document.id, len(ids))
        return len(ids)

    def delete_document(self, document_id: uuid.UUID) -> None:
        self._collection.delete(where={"document_id": str(document_id)})
        logger.info("Deleted vectors for document {}", document_id)

    def reindex_document(
        self,
        document: Document,
        pages: list[ParsedPage],
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
    ) -> int:
        self.delete_document(document.id)
        return self.index_document(document, pages, chunk_size, chunk_overlap)

    def query(
        self,
        query_text: str,
        top_k: int = 5,
        document_ids: list[uuid.UUID] | None = None,
        author: str | None = None,
    ) -> list[dict]:
        where: dict | None = None
        conditions = []
        if document_ids:
            conditions.append({"document_id": {"$in": [str(d) for d in document_ids]}})
        if author:
            conditions.append({"author": author})
        if len(conditions) == 1:
            where = conditions[0]
        elif len(conditions) > 1:
            where = {"$and": conditions}

        results = self._collection.query(
            query_texts=[query_text],
            n_results=top_k,
            where=where,
        )

        hits: list[dict] = []
        if not results["ids"] or not results["ids"][0]:
            return hits

        for i in range(len(results["ids"][0])):
            distance = results["distances"][0][i]
            metadata = results["metadatas"][0][i]
            hits.append(
                {
                    "chunk_id": results["ids"][0][i],
                    "text": results["documents"][0][i],
                    "metadata": metadata,
                    "relevance_score": max(0.0, 1.0 - distance),
                    "page": None if metadata.get("page") == NO_PAGE_SENTINEL else metadata.get("page"),
                }
            )
        return hits
