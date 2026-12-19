"""Turns meeting notes into validated tasks.

Two separate retry loops:
- transient provider errors: same request again, after a growing wait
- invalid output: a new request that includes the bad reply and what was wrong with it
"""

import asyncio
import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from pydantic import ValidationError

from app.config import Settings
from app.errors import InvalidModelOutput, ProviderError, TransientProviderError
from app.llm.base import LLMClient, LLMResponse, Message
from app.prompts import SYSTEM_PROMPT, repair_prompt, user_prompt
from app.schemas import ExtractionResult

logger = logging.getLogger("app.extraction")

MAX_BACKOFF_SECONDS = 20.0


class ExtractionService:
    def __init__(self, llm: LLMClient, settings: Settings, sleep: Callable[[float], Awaitable] = asyncio.sleep):
        self._llm = llm
        self._settings = settings
        self._sleep = sleep  # injectable so tests do not really wait

    async def extract(self, notes: str) -> ExtractionResult:
        request_id = uuid.uuid4().hex[:12]
        messages = [Message("user", user_prompt(notes))]
        max_tokens = self._settings.llm_max_output_tokens

        for attempt in range(1, self._settings.max_validation_retries + 2):
            response = await self._call(messages, max_tokens, request_id, attempt)

            if response.truncated:
                # the same limit would cut the reply off again, so give it more room
                logger.warning("output_truncated", extra={"data": {"request_id": request_id, "max_tokens": max_tokens}})
                max_tokens *= 2
                continue

            try:
                return ExtractionResult.model_validate_json(response.text)
            except ValidationError as exc:
                # error types only: messages and inputs could contain meeting content
                problems = sorted({e["type"] for e in exc.errors(include_input=False, include_url=False)})
                logger.warning(
                    "invalid_output", extra={"data": {"request_id": request_id, "attempt": attempt, "problems": problems}}
                )
                messages = [messages[0], Message("assistant", response.text), Message("user", repair_prompt(exc))]

        logger.error("extraction_failed", extra={"data": {"request_id": request_id, "reason": "invalid_output"}})
        raise InvalidModelOutput

    async def _call(self, messages: list[Message], max_tokens: int, request_id: str, attempt: int) -> LLMResponse:
        """One model call, retried if the failure is temporary. Every try is logged."""
        retries = 0
        while True:
            started = time.perf_counter()
            log = {"request_id": request_id, "attempt": attempt, "retry": retries, "model": self._llm.model}
            try:
                response = await self._llm.complete(
                    SYSTEM_PROMPT,
                    messages,
                    schema=ExtractionResult.model_json_schema(),
                    max_tokens=max_tokens,
                    timeout=self._settings.llm_timeout_seconds,
                )
            except ProviderError as exc:
                log |= {"latency_ms": _elapsed_ms(started), "outcome": exc.code, "detail": str(exc)}
                logger.warning("llm_call", extra={"data": log})
                if not isinstance(exc, TransientProviderError) or retries >= self._settings.max_transient_retries:
                    raise
                delay = exc.retry_after or self._settings.backoff_base_seconds * 2**retries
                if delay > MAX_BACKOFF_SECONDS:
                    raise  # e.g. a daily quota: waiting inside the request is pointless
                await self._sleep(delay)
                retries += 1
                continue

            log |= {
                "latency_ms": _elapsed_ms(started),
                "outcome": "truncated" if response.truncated else "ok",
                "input_tokens": response.input_tokens,
                "output_tokens": response.output_tokens,
                "cost_usd": self._cost(response),
            }
            logger.info("llm_call", extra={"data": log})
            return response

    def _cost(self, response: LLMResponse) -> float:
        total = (
            response.input_tokens * self._settings.input_price_per_million
            + response.output_tokens * self._settings.output_price_per_million
        )
        return round(total / 1_000_000, 8)


def _elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)
