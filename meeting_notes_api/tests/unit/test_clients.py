"""The provider clients against a fake HTTP transport."""

import json

import httpx
import pytest

from app.config import Settings
from app.errors import ProviderError, ProviderTimeout, RateLimited, TransientProviderError
from app.llm import build_llm_client
from app.llm.base import Message
from app.llm.gemini import GeminiClient
from app.llm.ollama import OllamaClient

ARGS = {"schema": {"type": "object"}, "max_tokens": 50, "timeout": 5}


def http_with(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def gemini_body(finish="STOP"):
    return {
        "candidates": [{"content": {"parts": [{"text": "{}"}]}, "finishReason": finish}],
        "usageMetadata": {"promptTokenCount": 11, "candidatesTokenCount": 3, "thoughtsTokenCount": 2},
    }


async def test_gemini_request_and_reply():
    seen = {}

    def handler(request):
        seen.update(url=str(request.url), key=request.headers["x-goog-api-key"], body=json.loads(request.content))
        return httpx.Response(200, json=gemini_body())

    client = GeminiClient(http_with(handler), "secret", "some-model")
    result = await client.complete("system", [Message("user", "hi"), Message("assistant", "bad")], **ARGS)

    assert (result.text, result.truncated, result.input_tokens, result.output_tokens) == ("{}", False, 11, 5)
    assert "secret" not in seen["url"] and seen["key"] == "secret"
    assert seen["body"]["generationConfig"]["temperature"] == 0
    assert [c["role"] for c in seen["body"]["contents"]] == ["user", "model"]


async def test_gemini_max_tokens_is_reported_as_truncated():
    client = GeminiClient(http_with(lambda r: httpx.Response(200, json=gemini_body("MAX_TOKENS"))), "k", "m")
    assert (await client.complete("s", [], **ARGS)).truncated


@pytest.mark.parametrize("body", [gemini_body("SAFETY"), {"promptFeedback": {}}, {"candidates": []}])
async def test_gemini_unusable_reply_is_a_provider_error(body):
    client = GeminiClient(http_with(lambda r: httpx.Response(200, json=body)), "k", "m")
    with pytest.raises(ProviderError):
        await client.complete("s", [], **ARGS)


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (429, RateLimited),
        (500, TransientProviderError),
        (503, TransientProviderError),
        (400, ProviderError),
        (401, ProviderError),
    ],
)
async def test_http_statuses(status, error):
    client = GeminiClient(http_with(lambda r: httpx.Response(status, headers={"retry-after": "4"})), "k", "m")
    with pytest.raises(error) as caught:
        await client.complete("s", [], **ARGS)
    assert type(caught.value) is error


@pytest.mark.parametrize(
    ("raised", "error"), [(httpx.ReadTimeout, ProviderTimeout), (httpx.ConnectError, TransientProviderError)]
)
async def test_network_failures(raised, error):
    def handler(request):
        raise raised("boom", request=request)

    client = OllamaClient(http_with(handler), "http://ollama", "m")
    with pytest.raises(error):
        await client.complete("s", [], **ARGS)


async def test_ollama_reply_and_truncation():
    body = {"message": {"content": "{}"}, "done_reason": "length", "prompt_eval_count": 9, "eval_count": 4}
    client = OllamaClient(http_with(lambda r: httpx.Response(200, json=body)), "http://ollama/", "m")
    result = await client.complete("s", [Message("user", "hi")], **ARGS)
    assert (result.truncated, result.input_tokens, result.output_tokens) == (True, 9, 4)


def test_gemini_without_a_key_fails_with_a_clear_message():
    settings = Settings(_env_file=None, llm_provider="gemini", gemini_api_key=None)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        build_llm_client(settings, httpx.AsyncClient())


def test_provider_defaults():
    settings = Settings(_env_file=None, llm_provider="ollama")
    assert (settings.llm_model, settings.llm_timeout_seconds, settings.output_price_per_million) == ("llama3.2:3b", 180, 0)
