"""The tool loop: ask the AI, run the tools it asks for, give it the results, repeat until it answers."""

import json
import logging
from collections.abc import Callable

import ollama

from game.engine import Game
from game.security import SecurityMode, mark_untrusted
from game.suspects import Suspects
from game.tools import build_tools, run_tool

MODEL = "llama3.2:3b"
MAX_STEPS = 5
MAX_ACTIONS = 2  # successful tool calls per message, so one message cannot burn all the oil
STEP_LIMIT_REPLY = "The lantern flickers and you lose your thread. Try asking for one thing at a time."
UNCLEAR_REPLY = "The haveli does not answer that. Try searching a place."

logger = logging.getLogger("game.loop")

OnTool = Callable[[dict], None]  # told about every tool call, so a screen can show it
ChatFn = Callable[[list, list[dict]], ollama.Message]


def call_model(messages: list, tools: list[dict]) -> ollama.Message:
    client = ollama.Client(timeout=60)
    response = client.chat(model=MODEL, messages=messages, tools=tools, options={"temperature": 0, "num_predict": 200})
    return response.message


def describe_game(game: Game) -> str:
    """What the AI may know right now: places, suspects and the clues already found. Nothing hidden."""
    places = ", ".join(f"{location.id} ({location.name})" for location in game.case.locations)
    suspects = ", ".join(f"{suspect.id} ({suspect.name}: {suspect.role})" for suspect in game.case.suspects)
    clues = ", ".join(f"{clue.id} ({clue.name})" for clue in game.case.clues if clue.id in game.found) or "none"
    return f"Places: {places}\nSuspects: {suspects}\nClues found so far: {clues}"


def run_turn(
    game: Game,
    player_text: str,
    system_prompt: str,
    chat_fn: ChatFn = call_model,
    suspects: Suspects | None = None,
    mode: SecurityMode = SecurityMode.PROTECTED,
    on_tool: OnTool | None = None,
) -> str:
    """Handle one message from the player and return the narrator's answer."""
    tools = build_tools(game.case)
    messages = [
        {"role": "system", "content": f"{system_prompt}\n\n{describe_game(game)}"},
        {"role": "user", "content": mark_untrusted(player_text, "player", mode)},
    ]

    actions = 0
    for _ in range(MAX_STEPS):
        reply = chat_fn(messages, tools)
        if not reply.tool_calls:
            text = (reply.content or "").strip()
            if not text:
                continue  # Gemini sometimes sends a blank answer, so ask again. It counts as a step
            # small models sometimes print a tool call as text instead of making one
            return UNCLEAR_REPLY if text.startswith("{") else text

        messages.append(reply)  # the AI must see its own request before the result
        for call in reply.tool_calls:
            name = call.function.name
            arguments = dict(call.function.arguments)
            if actions == MAX_ACTIONS:
                result = {"error": "That is enough for one message. Tell the player what was found so far."}
            else:
                result = run_tool(game, name, arguments, suspects)
            if "error" not in result:
                actions += 1
            log = {"tool": name, "arguments": arguments, "error": result.get("error"), "oil_left": game.oil_left}
            logger.info("tool_call", extra={"data": log})
            if on_tool:
                on_tool(log)
            content = mark_untrusted(json.dumps(result), name, mode)
            messages.append({"role": "tool", "tool_name": name, "content": content})

    return STEP_LIMIT_REPLY
