from collections.abc import Iterator

import anthropic

from app.core.config import settings
from app.core.exceptions import LLMProviderError
from app.core.logging import logger
from app.services.llm.base import LLMMessage, LLMProvider, LLMResponse, LLMStreamChunk

# USD per million tokens (input, output). Update if Anthropic pricing changes.
_PRICING_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-opus-4-8": (5.0, 25.0),
    "claude-sonnet-5": (3.0, 15.0),
    "claude-haiku-4-5": (1.0, 5.0),
}


def _estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    input_price, output_price = _PRICING_PER_MTOK.get(model, (3.0, 15.0))
    return (input_tokens / 1_000_000) * input_price + (output_tokens / 1_000_000) * output_price


def _to_api_messages(messages: list[LLMMessage]) -> list[dict]:
    return [{"role": m.role, "content": m.content} for m in messages]


class ClaudeProvider(LLMProvider):
    def __init__(self, api_key: str | None = None):
        self._client = anthropic.Anthropic(api_key=api_key or settings.anthropic_api_key)

    def generate(
        self,
        system_prompt: str,
        messages: list[LLMMessage],
        model: str,
        max_tokens: int = 4096,
        effort: str = "medium",
    ) -> LLMResponse:
        try:
            response = self._client.messages.create(
                model=model,
                max_tokens=max_tokens,
                system=system_prompt,
                messages=_to_api_messages(messages),
                output_config={"effort": effort},
            )
        except anthropic.AuthenticationError as exc:
            logger.error("Claude authentication error: {}", exc)
            raise LLMProviderError("Invalid Anthropic API key. Check ANTHROPIC_API_KEY in the backend .env file.") from exc
        except anthropic.RateLimitError as exc:
            logger.warning("Claude rate limit hit: {}", exc)
            raise LLMProviderError("Rate limit reached for the AI provider. Please retry in a moment.") from exc
        except anthropic.APIStatusError as exc:
            logger.error("Claude API error: {}", exc)
            raise LLMProviderError(f"The AI provider returned an error ({exc.status_code}).") from exc
        except anthropic.APIConnectionError as exc:
            logger.error("Claude connection error: {}", exc)
            raise LLMProviderError("Could not reach the AI provider. Check your network connection.") from exc

        text = "".join(block.text for block in response.content if block.type == "text")
        cost = _estimate_cost(model, response.usage.input_tokens, response.usage.output_tokens)
        logger.info(
            "claude_generate model={} in_tok={} out_tok={} cost_usd={:.5f}",
            model,
            response.usage.input_tokens,
            response.usage.output_tokens,
            cost,
        )
        return LLMResponse(
            content=text,
            model=model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            cost_usd=cost,
            stop_reason=response.stop_reason,
        )

    def stream_generate(
        self,
        system_prompt: str,
        messages: list[LLMMessage],
        model: str,
        max_tokens: int = 4096,
        effort: str = "medium",
    ) -> Iterator[LLMStreamChunk]:
        try:
            with self._client.messages.stream(
                model=model,
                max_tokens=max_tokens,
                system=system_prompt,
                messages=_to_api_messages(messages),
                output_config={"effort": effort},
            ) as stream:
                for text_delta in stream.text_stream:
                    yield LLMStreamChunk(text_delta=text_delta)

                final_message = stream.get_final_message()
        except anthropic.AuthenticationError as exc:
            logger.error("Claude authentication error: {}", exc)
            raise LLMProviderError("Invalid Anthropic API key. Check ANTHROPIC_API_KEY in the backend .env file.") from exc
        except anthropic.RateLimitError as exc:
            logger.warning("Claude rate limit hit: {}", exc)
            raise LLMProviderError("Rate limit reached for the AI provider. Please retry in a moment.") from exc
        except anthropic.APIStatusError as exc:
            logger.error("Claude API error: {}", exc)
            raise LLMProviderError(f"The AI provider returned an error ({exc.status_code}).") from exc
        except anthropic.APIConnectionError as exc:
            logger.error("Claude connection error: {}", exc)
            raise LLMProviderError("Could not reach the AI provider. Check your network connection.") from exc

        full_text = "".join(block.text for block in final_message.content if block.type == "text")
        cost = _estimate_cost(model, final_message.usage.input_tokens, final_message.usage.output_tokens)
        yield LLMStreamChunk(
            text_delta="",
            is_final=True,
            final_response=LLMResponse(
                content=full_text,
                model=model,
                input_tokens=final_message.usage.input_tokens,
                output_tokens=final_message.usage.output_tokens,
                cost_usd=cost,
                stop_reason=final_message.stop_reason,
            ),
        )

    def count_tokens(self, system_prompt: str, messages: list[LLMMessage], model: str) -> int:
        result = self._client.messages.count_tokens(
            model=model,
            system=system_prompt,
            messages=_to_api_messages(messages),
        )
        return result.input_tokens
