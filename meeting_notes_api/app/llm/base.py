"""The one interface the service knows about, plus the HTTP handling every provider shares."""

from dataclasses import dataclass
from typing import Literal, Protocol

import httpx

from app.errors import ProviderError, ProviderTimeout, RateLimited, TransientProviderError


@dataclass
class Message:
    role: Literal["user", "assistant"]
    text: str


@dataclass
class LLMResponse:
    text: str
    truncated: bool  # True when the reply was cut off by the max output tokens limit
    input_tokens: int
    output_tokens: int  # includes thinking tokens, which are billed as output


class LLMClient(Protocol):
    model: str

    async def complete(
        self, system: str, messages: list[Message], *, schema: dict, max_tokens: int, timeout: float
    ) -> LLMResponse: ...


def _retry_after(response: httpx.Response) -> float | None:
    try:
        return float(response.headers["retry-after"])
    except (KeyError, ValueError):
        return None


async def post_json(http: httpx.AsyncClient, url: str, body: dict, *, timeout: float, headers: dict | None = None) -> dict:
    """POST and translate every failure into one of our errors."""
    try:
        response = await http.post(url, json=body, headers=headers, timeout=timeout)
    except httpx.TimeoutException as exc:
        raise ProviderTimeout(f"no answer within {timeout}s") from exc
    except httpx.HTTPError as exc:
        raise TransientProviderError(f"network error: {type(exc).__name__}") from exc

    if response.status_code == 429:
        raise RateLimited("HTTP 429", retry_after=_retry_after(response))
    if response.status_code >= 500:
        raise TransientProviderError(f"HTTP {response.status_code}", retry_after=_retry_after(response))
    if response.status_code != 200:
        # bad key, unknown model, bad request: retrying cannot help
        raise ProviderError(f"HTTP {response.status_code}: {response.text[:300]}")
    try:
        data = response.json()
    except ValueError as exc:
        raise ProviderError("the provider's reply was not JSON") from exc
    if not isinstance(data, dict):
        raise ProviderError("unexpected reply shape")
    return data
