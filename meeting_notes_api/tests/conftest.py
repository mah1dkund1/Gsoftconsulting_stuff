import pytest

from app.config import Settings
from app.llm.base import LLMResponse


class FakeLLM:
    """Plays back a script: each item is a reply to return or an error to raise. No network."""

    model = "fake-model"

    def __init__(self, *script):
        self.script = list(script)
        self.calls = []

    async def complete(self, system, messages, *, schema, max_tokens, timeout):
        self.calls.append({"messages": list(messages), "max_tokens": max_tokens, "timeout": timeout})
        # the last item repeats, so FakeLLM(bad) means "always bad"
        item = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(item, Exception):
            raise item
        return item


def reply(text, *, truncated=False):
    return LLMResponse(text=text, truncated=truncated, input_tokens=100, output_tokens=20)


VALID = '{"tasks": [{"title": "Fix login bug", "assignee": "Ahmar", "due": "Friday"}]}'
INVALID = '{"tasks": [{"title": "Fix login bug"}]}'


@pytest.fixture
def settings():
    # _env_file=None so a developer's real .env cannot change test results
    return Settings(_env_file=None, llm_provider="gemini", gemini_api_key="test-key", backoff_base_seconds=1)
