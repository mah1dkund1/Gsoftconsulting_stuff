"""A local model served by Ollama."""

import httpx

from app.errors import ProviderError
from app.llm.base import LLMResponse, Message, post_json


class OllamaClient:
    def __init__(self, http: httpx.AsyncClient, base_url: str, model: str):
        self._http = http
        self._url = f"{base_url.rstrip('/')}/api/chat"
        self.model = model

    async def complete(
        self, system: str, messages: list[Message], *, schema: dict, max_tokens: int, timeout: float
    ) -> LLMResponse:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}]
            + [{"role": m.role, "content": m.text} for m in messages],
            "stream": False,
            "format": schema,
            "options": {"temperature": 0, "num_predict": max_tokens},
        }
        data = await post_json(self._http, self._url, body, timeout=timeout)
        try:
            text = data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise ProviderError("the reply had no message") from exc
        return LLMResponse(
            text=text,
            truncated=data.get("done_reason") == "length",
            input_tokens=data.get("prompt_eval_count", 0),
            output_tokens=data.get("eval_count", 0),
        )
