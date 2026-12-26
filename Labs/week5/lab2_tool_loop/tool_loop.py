"""Lab 2: a tool-calling loop written by hand, talking to a local model through Ollama.

Run: python tool_loop.py
Needs Ollama running with llama3.2:3b.
"""

import json
import os

import httpx

OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")
TIMEOUT_SECONDS = 180  # a 3b model on a CPU can be slow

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


def chat(messages: list[dict], tools: list[dict]) -> dict:
    """One call to the model. Returns Ollama's whole reply."""
    body = {"model": OLLAMA_MODEL, "messages": messages, "tools": tools, "stream": False}
    response = httpx.post(f"{OLLAMA_BASE_URL}/api/chat", json=body, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


if __name__ == "__main__":
    messages = [{"role": "user", "content": "What tasks does Sara have?"}]
    reply = chat(messages, [SEARCH_TASKS_TOOL])
    print(json.dumps(reply, indent=2))
