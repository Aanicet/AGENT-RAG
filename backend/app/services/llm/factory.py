from functools import lru_cache

from app.services.llm.base import LLMProvider
from app.services.llm.claude_provider import ClaudeProvider
from app.services.llm.groq_provider import GroqProvider

# Prefix-based routing. Model families whose names all share a vendor prefix
# (Claude, and future vendors like "gemini-" or "mistral-") are matched here —
# adding a new vendor only requires a new entry, no other code changes.
_PREFIX_REGISTRY: dict[str, type[LLMProvider]] = {
    "claude-": ClaudeProvider,
}

# Exact-match routing for vendors whose model names don't share a common
# prefix (Groq hosts third-party model names as-is: "llama-3.3-...",
# "openai/gpt-oss-...", "moonshotai/...").
_EXACT_REGISTRY: dict[str, type[LLMProvider]] = {
    "llama-3.3-70b-versatile": GroqProvider,
    "openai/gpt-oss-120b": GroqProvider,
    "moonshotai/kimi-k2-instruct": GroqProvider,
}


@lru_cache(maxsize=8)
def _build_provider(provider_cls: type[LLMProvider]) -> LLMProvider:
    return provider_cls()


def get_llm_provider(model: str) -> LLMProvider:
    provider_cls = _EXACT_REGISTRY.get(model)
    if provider_cls is None:
        for prefix, cls in _PREFIX_REGISTRY.items():
            if model.startswith(prefix):
                provider_cls = cls
                break
    if provider_cls is None:
        raise ValueError(f"No LLM provider registered for model '{model}'")
    return _build_provider(provider_cls)
