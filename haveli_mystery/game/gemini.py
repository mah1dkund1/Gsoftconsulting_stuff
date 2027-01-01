"""Gemini as the AI behind the loop. It translates our messages to Gemini's format, and the reply back."""

import logging
import time
from collections.abc import Callable

import httpx
from ollama import Message
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MAX_RETRIES = 2  # so at most 3 tries
MAX_WAIT_SECONDS = 20  # a longer wait means a daily limit, and the player should not sit through that

logger = logging.getLogger("game.gemini")


class GeminiSettings(BaseSettings):
    """Read from the .env file. SecretStr prints as ****, so the key cannot end up in a log by accident."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: SecretStr
    gemini_model: str = "gemini-3.5-flash-lite"
    # paid prices in USD per million tokens. The free tier costs nothing; this shows what a game would cost
    input_price: float = 0.30
    output_price: float = 2.50


class GeminiReply(Message):
    """A reply in the shape the loop knows, plus Gemini's original, which must be sent back unchanged."""

    original: dict


def to_contents(messages: list) -> list[dict]:
    """Our messages in Gemini's format. The system prompt is left out: Gemini takes it separately."""
    contents = []
    waiting: list[dict] = []  # tool requests that have no result yet, in order
    for message in messages:
        if isinstance(message, GeminiReply):
            contents.append(message.original)
            waiting = [part["functionCall"] for part in message.original["parts"] if "functionCall" in part]
            contents.append({"role": "user", "parts": []})  # all the results go together in one message
        elif message["role"] == "tool":
            call = waiting.pop(0)
            result = {"name": call["name"], "response": {"result": message["content"]}}
            if "id" in call:
                result["id"] = call["id"]
            contents[-1]["parts"].append({"functionResponse": result})
        elif message["role"] == "user":
            contents.append({"role": "user", "parts": [{"text": message["content"]}]})
        elif message["role"] == "assistant":  # an earlier answer from a suspect
            contents.append({"role": "model", "parts": [{"text": message["content"]}]})
    return contents


def to_reply(data: dict) -> GeminiReply:
    """Gemini's answer in the shape the loop knows. No parts means it was blocked or came back empty."""
    candidates = data.get("candidates") or [{}]
    content = {"role": "model", "parts": [], **candidates[0].get("content", {})}
    calls = [
        Message.ToolCall(function=Message.ToolCall.Function(name=call["name"], arguments=call.get("args", {})))
        for call in (part["functionCall"] for part in content["parts"] if "functionCall" in part)
    ]
    text = "".join(part.get("text", "") for part in content["parts"] if not part.get("thought"))
    return GeminiReply(role="assistant", content=text, tool_calls=calls or None, original=content)


def describe_error(error: httpx.HTTPError) -> str:
    if isinstance(error, httpx.HTTPStatusError):
        return f"HTTP {error.response.status_code}"
    return type(error).__name__  # for example ReadTimeout or ConnectError


def is_daily_limit(error: httpx.HTTPError) -> bool:
    """Gemini uses 429 for two limits: per minute, where waiting helps, and per day, where it does not."""
    return isinstance(error, httpx.HTTPStatusError) and error.response.status_code == 429 and "PerDay" in error.response.text


def get_wait(error: httpx.HTTPError, retry: int) -> float | None:
    """Seconds to wait before trying again, or None if trying again cannot help."""
    if is_daily_limit(error):
        return None
    wait = 2.0**retry  # 1 second, then 2
    if isinstance(error, httpx.HTTPStatusError):
        response = error.response
        if response.status_code != 429 and response.status_code < 500:
            return None  # a wrong key or a bad request fails the same way every time
        retry_after = response.headers.get("retry-after", "")
        if retry_after.isdigit():
            wait = float(retry_after)
    return wait if wait <= MAX_WAIT_SECONDS else None


class GeminiClient:
    """Call it like a function: it fits run_turn's chat_fn."""

    def __init__(self, settings: GeminiSettings, http: httpx.Client | None = None, sleep: Callable[[float], None] = time.sleep):
        self.settings = settings
        self.url = URL.format(model=settings.gemini_model)
        # the key goes in a header, never in the URL, because URLs end up in logs
        self.headers = {"x-goog-api-key": settings.gemini_api_key.get_secret_value()}
        self.http = http or httpx.Client(timeout=20)
        self.sleep = sleep  # replaced in tests, so they do not really wait
        self.total_calls = 0
        self.total_tokens = 0
        self.total_cost = 0.0

    def __call__(self, messages: list, tools: list[dict]) -> GeminiReply:
        body = {
            "systemInstruction": {"parts": [{"text": messages[0]["content"]}]},
            "contents": to_contents(messages),
            "tools": [{"functionDeclarations": [tool["function"] for tool in tools]}],
            "generationConfig": {
                "temperature": 0,
                "maxOutputTokens": 300,
                "thinkingConfig": {"thinkingLevel": "minimal"},
            },
        }
        return to_reply(self._post(body))

    def ask_json(self, system_prompt: str, messages: list[dict], schema: dict) -> str:
        """A plain question without tools, answered as JSON. Used for the suspects."""
        body = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": to_contents(messages),
            "generationConfig": {
                "temperature": 0.7,  # a little variety, so a suspect does not sound like a recording
                "maxOutputTokens": 300,
                "responseMimeType": "application/json",
                "responseJsonSchema": schema,
                "thinkingConfig": {"thinkingLevel": "minimal"},
            },
        }
        return to_reply(self._post(body)).content

    def _post(self, body: dict) -> dict:
        """Send the request. If the failure is temporary, wait and try again. Every try is logged."""
        retry = 0
        while True:
            started = time.perf_counter()
            try:
                response = self.http.post(self.url, json=body, headers=self.headers)
                response.raise_for_status()
            except httpx.HTTPError as error:
                wait = get_wait(error, retry)
                self._log(started, retry, outcome=describe_error(error))
                if wait is None or retry == MAX_RETRIES:
                    raise
                self.sleep(wait)
                retry += 1
            else:
                data = response.json()
                self._log(started, retry, outcome="ok", **self._count_usage(data.get("usageMetadata", {})))
                return data

    def _count_usage(self, usage: dict) -> dict:
        """Add this call to the game's totals and return its numbers for the log."""
        tokens_in = usage.get("promptTokenCount", 0)
        tokens_out = usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)  # thinking is billed too
        cost = (tokens_in * self.settings.input_price + tokens_out * self.settings.output_price) / 1_000_000
        self.total_calls += 1
        self.total_tokens += tokens_in + tokens_out
        self.total_cost += cost
        return {"input_tokens": tokens_in, "output_tokens": tokens_out, "cost_usd": round(cost, 8)}

    def _log(self, started: float, retry: int, **details) -> None:
        latency_ms = round((time.perf_counter() - started) * 1000)
        data = {"model": self.settings.gemini_model, "retry": retry, "latency_ms": latency_ms, **details}
        logger.log(logging.INFO if details["outcome"] == "ok" else logging.WARNING, "llm_call", extra={"data": data})
