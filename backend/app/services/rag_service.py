import time
import uuid

from app.core.config import settings
from app.core.exceptions import InvalidModelError
from app.schemas.chat import SourceCitation
from app.services.indexing_service import IndexingService
from app.services.llm.base import LLMMessage, LLMResponse
from app.services.llm.factory import get_llm_provider

NO_INFO_FALLBACK = "Je ne trouve aucune information dans votre base documentaire."

SYSTEM_PROMPT_TEMPLATE = """Tu es un assistant IA d'entreprise qui répond aux questions en te basant \
EXCLUSIVEMENT sur les extraits de documents fournis ci-dessous dans le contexte.

Règles strictes :
1. Réponds uniquement à partir des informations présentes dans le contexte fourni.
2. Si le contexte ne contient pas l'information nécessaire pour répondre, réponds EXACTEMENT : \
"{fallback}"
3. Cite systématiquement tes sources en mentionnant le nom du document et, si disponible, le numéro \
de page, sous la forme (Source : nom_du_document, page X).
4. Ne fais aucune supposition et n'invente jamais d'information absente du contexte.
5. Réponds dans la langue de la question posée par l'utilisateur.

Contexte documentaire :
---
{context}
---
"""


class RAGService:
    def __init__(self):
        self.indexer = IndexingService()

    def _build_context(self, hits: list[dict]) -> str:
        parts = []
        total_chars = 0
        for hit in hits:
            meta = hit["metadata"]
            page_info = f", page {hit['page']}" if hit.get("page") else ""
            header = f"[Document : {meta['filename']}{page_info}]"
            block = f"{header}\n{hit['text']}"
            if total_chars + len(block) > settings.max_context_chars:
                remaining = settings.max_context_chars - total_chars
                if remaining <= 0:
                    break
                block = block[:remaining]
            parts.append(block)
            total_chars += len(block)
            if total_chars >= settings.max_context_chars:
                break
        return "\n\n".join(parts)

    def _to_citations(self, hits: list[dict]) -> list[SourceCitation]:
        citations = []
        for hit in hits:
            meta = hit["metadata"]
            citations.append(
                SourceCitation(
                    document_id=uuid.UUID(meta["document_id"]),
                    filename=meta["filename"],
                    page=hit.get("page"),
                    relevance_score=round(hit["relevance_score"], 4),
                    excerpt=hit["text"][:300],
                )
            )
        return citations

    def answer(
        self,
        query: str,
        conversation_history: list[LLMMessage] | None = None,
        model: str | None = None,
        top_k: int | None = None,
        document_ids: list[uuid.UUID] | None = None,
    ) -> tuple[LLMResponse, list[SourceCitation], int]:
        model = model or settings.default_llm_model
        top_k = top_k or settings.default_top_k

        started_at = time.monotonic()

        hits = self.indexer.query(query_text=query, top_k=top_k, document_ids=document_ids)

        if not hits:
            elapsed_ms = int((time.monotonic() - started_at) * 1000)
            return (
                LLMResponse(
                    content=NO_INFO_FALLBACK,
                    model=model,
                    input_tokens=0,
                    output_tokens=0,
                    cost_usd=0.0,
                    stop_reason="no_context",
                ),
                [],
                elapsed_ms,
            )

        context = self._build_context(hits)
        system_prompt = SYSTEM_PROMPT_TEMPLATE.format(fallback=NO_INFO_FALLBACK, context=context)

        messages = list(conversation_history or [])
        messages.append(LLMMessage(role="user", content=query))

        try:
            provider = get_llm_provider(model)
        except ValueError as exc:
            raise InvalidModelError(
                f"Unknown model '{model}'. Available models: {', '.join(settings.available_models)}."
            ) from exc
        response = provider.generate(
            system_prompt=system_prompt,
            messages=messages,
            model=model,
            effort=settings.default_llm_effort,
        )

        elapsed_ms = int((time.monotonic() - started_at) * 1000)
        citations = self._to_citations(hits) if NO_INFO_FALLBACK not in response.content else []
        return response, citations, elapsed_ms
