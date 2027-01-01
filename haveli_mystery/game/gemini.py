"""Gemini as the AI behind the loop. It translates our messages to Gemini's format, and the reply back."""

import httpx
from ollama import Message
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class GeminiSettings(BaseSettings):
    """Read from the .env file. SecretStr prints as ****, so the key cannot end up in a log by accident."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: SecretStr
    gemini_model: str = "gemini-3.5-flash-lite"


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


class GeminiClient:
    """Call it like a function: it fits run_turn's chat_fn."""

    def __init__(self, settings: GeminiSettings, http: httpx.Client | None = None):
        self.url = URL.format(model=settings.gemini_model)
        # the key goes in a header, never in the URL, because URLs end up in logs
        self.headers = {"x-goog-api-key": settings.gemini_api_key.get_secret_value()}
        self.http = http or httpx.Client(timeout=30)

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
        response = self.http.post(self.url, json=body, headers=self.headers)
        response.raise_for_status()
        return to_reply(response.json())
