from collections.abc import Iterator

import groq

from app.core.config import settings
from app.core.exceptions import LLMProviderError
from app.core.logging import logger
from app.services.llm.base import LLMMessage, LLMProvider, LLMResponse, LLMStreamChunk

# USD per million tokens (input, output). Approximate — verify against
# https://groq.com/pricing before relying on cost estimates for billing.
_PRICING_PER_MTOK: dict[str, tuple[float, float]] = {
    "llama-3.3-70b-versatile": (0.59, 0.79),
    "openai/gpt-oss-120b": (0.15, 0.75),
    "moonshotai/kimi-k2-instruct": (1.0, 3.0),
}


def _estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    input_price, output_price = _PRICING_PER_MTOK.get(model, (0.59, 0.79))
    return (input_tokens / 1_000_000) * input_price + (output_tokens / 1_000_000) * output_price


def _to_api_messages(system_prompt: str, messages: list[LLMMessage]) -> list[dict]:
    api_messages = [{"role": "system", "content": system_prompt}]
    api_messages.extend({"role": m.role, "content": m.content} for m in messages)
    return api_messages


class GroqProvider(LLMProvider):
    def __init__(self, api_key: str | None = None):
        self._client = groq.Groq(api_key=api_key or settings.groq_api_key)

    def generate(
        self,
        system_prompt: str,
        messages: list[LLMMessage],
        model: str,
        max_tokens: int = 4096,
        effort: str = "medium",
    ) -> LLMResponse:
        try:
            response = self._client.chat.completions.create(
                model=model,
                max_tokens=max_tokens,
                messages=_to_api_messages(system_prompt, messages),
            )
        except groq.AuthenticationError as exc:
            logger.error("Groq authentication error: {}", exc)
            raise LLMProviderError("Invalid Groq API key. Check GROQ_API_KEY in the backend .env file.") from exc
        except groq.RateLimitError as exc:
            logger.warning("Groq rate limit hit: {}", exc)
            raise LLMProviderError("Rate limit reached for the AI provider. Please retry in a moment.") from exc
        except groq.APIStatusError as exc:
            logger.error("Groq API error: {}", exc)
            raise LLMProviderError(f"The AI provider returned an error ({exc.status_code}).") from exc
        except groq.APIConnectionError as exc:
            logger.error("Groq connection error: {}", exc)
            raise LLMProviderError("Could not reach the AI provider. Check your network connection.") from exc

        text = response.choices[0].message.content or ""
        input_tokens = response.usage.prompt_tokens
        output_tokens = response.usage.completion_tokens
        cost = _estimate_cost(model, input_tokens, output_tokens)
        logger.info(
            "groq_generate model={} in_tok={} out_tok={} cost_usd={:.5f}",
            model,
            input_tokens,
            output_tokens,
            cost,
        )
        return LLMResponse(
            content=text,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
            stop_reason=response.choices[0].finish_reason,
        )

    def stream_generate(
        self,
        system_prompt: str,
        messages: list[LLMMessage],
        model: str,
        max_tokens: int = 4096,
        effort: str = "medium",
    ) -> Iterator[LLMStreamChunk]:
        full_text_parts: list[str] = []
        finish_reason: str | None = None
        try:
            stream = self._client.chat.completions.create(
                model=model,
                max_tokens=max_tokens,
                messages=_to_api_messages(system_prompt, messages),
                stream=True,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content or ""
                if chunk.choices[0].finish_reason:
                    finish_reason = chunk.choices[0].finish_reason
                if delta:
                    full_text_parts.append(delta)
                    yield LLMStreamChunk(text_delta=delta)
        except groq.AuthenticationError as exc:
            logger.error("Groq authentication error: {}", exc)
            raise LLMProviderError("Invalid Groq API key. Check GROQ_API_KEY in the backend .env file.") from exc
        except groq.RateLimitError as exc:
            logger.warning("Groq rate limit hit: {}", exc)
            raise LLMProviderError("Rate limit reached for the AI provider. Please retry in a moment.") from exc
        except groq.APIStatusError as exc:
            logger.error("Groq API error: {}", exc)
            raise LLMProviderError(f"The AI provider returned an error ({exc.status_code}).") from exc
        except groq.APIConnectionError as exc:
            logger.error("Groq connection error: {}", exc)
            raise LLMProviderError("Could not reach the AI provider. Check your network connection.") from exc

        full_text = "".join(full_text_parts)
        input_tokens = self.count_tokens(system_prompt, messages, model)
        output_tokens = self._approximate_tokens(full_text)
        cost = _estimate_cost(model, input_tokens, output_tokens)
        yield LLMStreamChunk(
            text_delta="",
            is_final=True,
            final_response=LLMResponse(
                content=full_text,
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost_usd=cost,
                stop_reason=finish_reason,
            ),
        )

    @staticmethod
    def _approximate_tokens(text: str) -> int:
        # Groq exposes no standalone tokenizer/count endpoint; ~4 chars/token
        # is a standard rough estimate for English/French text.
        return max(1, len(text) // 4)

    def count_tokens(self, system_prompt: str, messages: list[LLMMessage], model: str) -> int:
        combined = system_prompt + "".join(m.content for m in messages)
        return self._approximate_tokens(combined)
