"""Google Gemini over its generateContent REST endpoint."""

import httpx

from app.errors import ProviderError
from app.llm.base import LLMResponse, Message, post_json

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiClient:
    def __init__(self, http: httpx.AsyncClient, api_key: str, model: str):
        self._http = http
        self._api_key = api_key
        self.model = model

    async def complete(
        self, system: str, messages: list[Message], *, schema: dict, max_tokens: int, timeout: float
    ) -> LLMResponse:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [
                {"role": "model" if m.role == "assistant" else "user", "parts": [{"text": m.text}]} for m in messages
            ],
            "generationConfig": {
                "temperature": 0,
                "maxOutputTokens": max_tokens,
                "responseMimeType": "application/json",
                "responseJsonSchema": schema,
                # extraction needs no reasoning, and thinking tokens are billed
                "thinkingConfig": {"thinkingLevel": "minimal"},
            },
        }
        data = await post_json(
            self._http,
            f"{BASE_URL}/models/{self.model}:generateContent",
            body,
            timeout=timeout,
            headers={"x-goog-api-key": self._api_key},  # a header, so the key never appears in a URL
        )
        try:
            candidate = data["candidates"][0]
            finish = candidate.get("finishReason")
            parts = candidate.get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            usage = data.get("usageMetadata", {})
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            # no candidates at all usually means the prompt was blocked
            raise ProviderError("the reply had no candidate") from exc
        if finish not in ("STOP", "MAX_TOKENS"):
            raise ProviderError(f"generation stopped: {finish}")
        return LLMResponse(
            text=text,
            truncated=finish == "MAX_TOKENS",
            input_tokens=usage.get("promptTokenCount", 0),
            output_tokens=usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0),
        )
