"""The tool loop, written by hand: ask the model, run the tools it asks for, ask again, until it answers in words.

A reply from the model is either words (the final answer) or a list of tool requests.
"""

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import httpx

from assistant import config
from assistant.db import TaskStore
from assistant.tools import build_tools, execute_tool


class StepLimitExceeded(RuntimeError):
    """The model kept asking for tools and never answered."""


@dataclass
class Call:
    """One tool request from the model, and what came back."""

    name: str
    arguments: object
    outcome: dict

    @property
    def failed(self) -> bool:
        return "error" in self.outcome


@dataclass
class Run:
    answer: str
    calls: list[Call] = field(default_factory=list)
    model_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0.0


def chat(messages: list[dict], tools: list[dict]) -> dict:
    """One call to the model. Returns Ollama's whole reply."""
    body = {
        "model": config.OLLAMA_MODEL,
        "messages": messages,
        "tools": tools,
        "stream": False,
        "options": {"temperature": 0},  # an assistant that changes data should not be random
    }
    response = httpx.post(f"{config.OLLAMA_BASE_URL}/api/chat", json=body, timeout=config.TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def run(
    question: str,
    store: TaskStore,
    system_prompt: str = "",
    max_steps: int = config.MAX_STEPS,
    verbose: bool = False,
    chat_fn: Callable[[list[dict], list[dict]], dict] = chat,
) -> Run:
    """Answer one question. chat_fn is the model, and tests replace it with a scripted fake."""

    def log(*parts):
        if verbose:
            print(*parts)

    tools = build_tools(store)
    schemas = [tool.schema() for tool in tools.values()]
    # an empty system prompt means no system message at all: the baseline
    messages = [{"role": "system", "content": system_prompt}] if system_prompt else []
    messages.append({"role": "user", "content": question})
    result = Run(answer="")

    for step in range(1, max_steps + 1):
        started = time.perf_counter()
        reply = chat_fn(messages, schemas)
        result.seconds += time.perf_counter() - started
        message = reply["message"]
        messages.append(message)
        result.model_calls += 1
        result.tokens_in += reply.get("prompt_eval_count", 0)
        result.tokens_out += reply.get("eval_count", 0)

        # a reply is either words (the final answer) or a list of tool requests
        tool_calls = message.get("tool_calls")
        if not tool_calls:
            log(f"step {step}: the model answered")
            result.answer = message.get("content") or ""
            return result

        # run every request in the list, then ask again
        for tool_call in tool_calls:
            call = tool_call.get("function", {})
            name, arguments = call.get("name", ""), call.get("arguments")
            log(f"step {step}: the model asked for {name} {arguments}")
            outcome = execute_tool(tools, name, arguments)
            log(f"step {step}: the tool returned {outcome}")
            result.calls.append(Call(name, arguments, outcome))
            messages.append({"role": "tool", "tool_name": name, "content": json.dumps(outcome)})

    raise StepLimitExceeded(f"no final answer after {max_steps} steps")
