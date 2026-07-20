from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass


@dataclass
class LLMMessage:
    role: str  # "user" | "assistant"
    content: str


@dataclass
class LLMResponse:
    content: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    stop_reason: str | None = None


@dataclass
class LLMStreamChunk:
    text_delta: str
    is_final: bool = False
    final_response: LLMResponse | None = None


class LLMProvider(ABC):
    """Abstraction over a chat-completion LLM backend.

    Concrete providers (Claude today; OpenAI/Gemini/Mistral/Ollama later)
    implement this interface so the rest of the app never depends on a
    specific vendor SDK.
    """

    @abstractmethod
    def generate(
        self,
        system_prompt: str,
        messages: list[LLMMessage],
        model: str,
        max_tokens: int = 4096,
        effort: str = "medium",
    ) -> LLMResponse:
        raise NotImplementedError

    @abstractmethod
    def stream_generate(
        self,
        system_prompt: str,
        messages: list[LLMMessage],
        model: str,
        max_tokens: int = 4096,
        effort: str = "medium",
    ) -> Iterator[LLMStreamChunk]:
        raise NotImplementedError

    @abstractmethod
    def count_tokens(self, system_prompt: str, messages: list[LLMMessage], model: str) -> int:
        raise NotImplementedError
