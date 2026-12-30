"""Lab 3: the Lab 2 flow rebuilt with LangChain, to compare it with the loop written by hand.

Same tool, same arguments check, same model, same step limit. The loop itself is LangChain's.

Run: python agent.py "What tasks does Sara have?"
Needs Ollama running with llama3.2:3b.
"""

import os
import sys
from typing import Annotated

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolErrorMiddleware
from langchain_core.tools import tool
from langchain_ollama import ChatOllama
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")
TIMEOUT_SECONDS = 180  # a 3b model on a CPU can be slow
MAX_STEPS = 5  # model calls

# Fake data standing in for a database.
TASKS = [
    {"title": "Profile the checkout API calls", "assignee": "Bilal", "due": "Friday"},
    {"title": "Compress the product images", "assignee": "Ahmar", "due": "next release"},
    {"title": "Draft the CSV export requirements", "assignee": "Hina", "due": "March 12"},
    {"title": "Book the client demo", "assignee": "Sara", "due": "March 24"},
    {"title": "Update the onboarding docs", "assignee": "Sara", "due": None},
]


class SearchTasksArgs(BaseModel):
    """What a valid call to search_tasks looks like. LangChain checks the model's arguments against this."""

    model_config = ConfigDict(extra="forbid")
    assignee: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1), Field(description="The person's name, such as Sara.")
    ]


@tool(args_schema=SearchTasksArgs)
def search_tasks(assignee: str) -> list[dict]:
    """Find the tasks assigned to one person."""
    return [task for task in TASKS if task["assignee"].lower() == assignee.lower()]


def tool_failed(error: Exception, request) -> str:
    """What the model is told when a tool raises. LangChain's default is to crash the run instead."""
    return f"the tool failed: {type(error).__name__}: {error}"


def build_agent(system_prompt: str = "", max_steps: int = MAX_STEPS, model=None, catch_tool_errors: bool = True):
    """The agent: LangChain runs the ask, run the tool, ask again loop."""
    model = model or ChatOllama(
        model=OLLAMA_MODEL, base_url=OLLAMA_BASE_URL, client_kwargs={"timeout": TIMEOUT_SECONDS}
    )
    return create_agent(
        model,
        [search_tasks],
        system_prompt=system_prompt or None,  # empty means no system message, as in Labs 1 and 2
        middleware=[
            ModelCallLimitMiddleware(run_limit=max_steps, exit_behavior="error"),
            *([ToolErrorMiddleware(tool_failed)] if catch_tool_errors else []),
        ],
    )


def run(question: str, system_prompt: str = "", max_steps: int = MAX_STEPS, verbose: bool = False, model=None) -> str:
    """Returns the final answer. With verbose=True it prints a trace of the messages afterwards."""
    agent = build_agent(system_prompt, max_steps, model)
    result = agent.invoke({"messages": [{"role": "user", "content": question}]})
    messages = result["messages"]

    if verbose:
        step = 0
        for message in messages:
            if message.type == "ai":
                step += 1
                usage = message.usage_metadata or {}
                print(f"step {step}: model call, {usage.get('input_tokens', 0)} tokens in, {usage.get('output_tokens', 0)} out")
                for call in message.tool_calls:
                    print(f"step {step}: the model asked for {call['name']} {call['args']}")
                if not message.tool_calls:
                    print(f"step {step}: the model answered")
            elif message.type == "tool":
                print(f"step {step}: the tool returned {message.content} (status: {message.status})")
    return messages[-1].content


if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "What tasks does Sara have?"
    print("final answer:", run(question, verbose=True))
