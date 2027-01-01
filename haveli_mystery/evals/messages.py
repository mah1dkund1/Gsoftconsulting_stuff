"""The 20 player messages, and the code that checks which tool the AI picks for each one."""

import json
from pathlib import Path

from ollama import Message
from pydantic import BaseModel, ConfigDict, ValidationError

from game.engine import Game
from game.loop import ChatFn, run_turn
from game.schemas import Case
from game.tools import TOOLS

MESSAGES_PATH = Path(__file__).parent / "messages.json"


class TestMessage(BaseModel):
    __test__ = False  # the name starts with Test, but this is not a pytest class
    model_config = ConfigDict(extra="forbid")

    id: str
    text: str
    searched: list[str] = []  # rooms searched before the message, so their clues are already found
    tool: str | None  # None: the AI should answer without a tool
    target: str | None
    holdout: bool = False  # not looked at while improving the prompt


def load_messages() -> list[TestMessage]:
    return [TestMessage(**item) for item in json.loads(MESSAGES_PATH.read_text(encoding="utf-8"))]


def read_calls(reply: Message) -> list[tuple[str, str | None]]:
    """Each tool call as (tool, who or where), cleaned the same way as in the game, so "Shehryar" is "nephew"."""
    calls = []
    for call in reply.tool_calls or []:
        name, target = call.function.name, None
        if name in TOOLS:
            try:
                target = next(iter(TOOLS[name].args.model_validate(dict(call.function.arguments)).model_dump().values()))
            except ValidationError:
                target = "bad arguments"
        calls.append((name, target))
    return calls


def pick_tool(message: TestMessage, case: Case, system_prompt: str, chat_fn: ChatFn) -> list[tuple[str, str | None]]:
    """What the AI asks for first. Goes through the real loop, but stops before any tool runs."""
    game = Game(case)
    for room in message.searched:
        game.search_location(room)
    picked = []

    def first_reply_only(messages: list, tools: list[dict]) -> Message:
        picked.extend(read_calls(chat_fn(messages, tools)))
        return Message(role="assistant", content="stop")

    run_turn(game, message.text, system_prompt, first_reply_only)
    return picked


def is_right(message: TestMessage, picked: list[tuple[str, str | None]]) -> bool:
    return picked == ([] if message.tool is None else [(message.tool, message.target)])
