"""Lab 1: the Lab 2 tool loop, copied, with one change: the system prompt can be set.

The code stays fixed in this lab. Only the system prompt changes, so a change in the pass rate
can be credited to the prompt.

Run: python assistant.py "What tasks does Sara have?"
Needs Ollama running with llama3.2:3b.
"""

import json
import os
import sys
import time
from typing import Annotated

import httpx
from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError

OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")
TIMEOUT_SECONDS = 180  # a 3b model on a CPU can be slow
MAX_STEPS = 5  # one step is one call to the model

# What we tell the model about the tool. The model never runs it, it can only ask for it.
SEARCH_TASKS_TOOL = {
    "type": "function",
    "function": {
        "name": "search_tasks",
        "description": "Find the tasks assigned to one person.",
        "parameters": {
            "type": "object",
            "properties": {"assignee": {"type": "string", "description": "The person's name, such as Sara."}},
            "required": ["assignee"],
        },
    },
}


# Fake data standing in for a database.
TASKS = [
    {"title": "Profile the checkout API calls", "assignee": "Bilal", "due": "Friday"},
    {"title": "Compress the product images", "assignee": "Ahmar", "due": "next release"},
    {"title": "Draft the CSV export requirements", "assignee": "Hina", "due": "March 12"},
    {"title": "Book the client demo", "assignee": "Sara", "due": "March 24"},
    {"title": "Update the onboarding docs", "assignee": "Sara", "due": None},
]


class SearchTasksArgs(BaseModel):
    """What a valid call to search_tasks looks like. The model's arguments must pass this first."""

    model_config = ConfigDict(extra="forbid")  # a key we did not ask for is an error
    assignee: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def search_tasks(assignee: str) -> list[dict]:
    """The real tool: an ordinary function, no AI in it."""
    return [task for task in TASKS if task["assignee"].lower() == assignee.lower()]


# tool name -> (the arguments it accepts, the function that runs it)
TOOLS = {"search_tasks": (SearchTasksArgs, search_tasks)}


def run_tool(name: str, arguments: dict) -> dict:
    """Run one tool request. It never raises: a problem comes back as {"error": ...} for the model to read."""
    if name not in TOOLS:
        return {"error": f"unknown tool {name!r}. The tools are: {', '.join(TOOLS)}"}
    arguments_model, function = TOOLS[name]
    try:
        args = arguments_model.model_validate(arguments)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(map(str, e['loc'])) or 'arguments'}: {e['msg']}"
            for e in error.errors(include_input=False, include_url=False)
        )
        return {"error": f"invalid arguments: {problems}. Call the tool again with valid arguments."}
    try:
        return {"result": function(**args.model_dump())}
    except Exception as error:  # a tool can fail in any way, and the loop must survive it
        return {"error": f"the tool failed: {type(error).__name__}: {error}"}


def chat(messages: list[dict], tools: list[dict]) -> dict:
    """One call to the model. Returns Ollama's whole reply."""
    body = {"model": OLLAMA_MODEL, "messages": messages, "tools": tools, "stream": False}
    response = httpx.post(f"{OLLAMA_BASE_URL}/api/chat", json=body, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def run(question: str, system_prompt: str = "", max_steps: int = MAX_STEPS, verbose: bool = False) -> str:
    """The tool loop. Returns the model's final answer. With verbose=True it prints a trace of every step."""

    def log(*parts):
        if verbose:
            print(*parts)

    # an empty system prompt means no system message at all: the baseline
    messages = [{"role": "system", "content": system_prompt}] if system_prompt else []
    messages.append({"role": "user", "content": question})
    model_calls = seconds = tokens_in = tokens_out = 0

    try:
        for step in range(1, max_steps + 1):
            # ask the model, and keep its reply in the conversation
            started = time.perf_counter()
            reply = chat(messages, [SEARCH_TASKS_TOOL])
            took = time.perf_counter() - started
            message = reply["message"]
            messages.append(message)

            # the token counts are what Ollama reports for this call
            model_calls += 1
            seconds += took
            tokens_in += reply.get("prompt_eval_count", 0)
            tokens_out += reply.get("eval_count", 0)
            log(
                f"step {step}: model call, {took:.1f} s, "
                f"{reply.get('prompt_eval_count', 0)} tokens in, {reply.get('eval_count', 0)} out"
            )

            # a reply is either words (the final answer) or a list of tool requests
            tool_calls = message.get("tool_calls")
            if not tool_calls:
                log(f"step {step}: the model answered")
                return message["content"]

            # run every request in the list, then ask the model again
            for tool_call in tool_calls:
                call = tool_call["function"]
                log(f"step {step}: the model asked for {call['name']} {call['arguments']}")
                outcome = run_tool(call["name"], call["arguments"])
                log(f"step {step}: the tool returned {outcome}")
                messages.append({"role": "tool", "tool_name": call["name"], "content": json.dumps(outcome)})

        raise RuntimeError(f"no final answer after {max_steps} steps")
    finally:
        log(f"total: {model_calls} model calls, {seconds:.1f} s, {tokens_in} tokens in, {tokens_out} out")


if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "What tasks does Sara have?"
    print("final answer:", run(question, verbose=True))
