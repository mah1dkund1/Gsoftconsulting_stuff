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


# Fake data standing in for a database.
TASKS = [
    {"title": "Profile the checkout API calls", "assignee": "Bilal", "due": "Friday"},
    {"title": "Compress the product images", "assignee": "Ahmar", "due": "next release"},
    {"title": "Draft the CSV export requirements", "assignee": "Hina", "due": "March 12"},
    {"title": "Book the client demo", "assignee": "Sara", "due": "March 24"},
    {"title": "Update the onboarding docs", "assignee": "Sara", "due": None},
]


def search_tasks(assignee: str) -> list[dict]:
    """The real tool: an ordinary function, no AI in it."""
    return [task for task in TASKS if task["assignee"].lower() == assignee.lower()]


def chat(messages: list[dict], tools: list[dict]) -> dict:
    """One call to the model. Returns Ollama's whole reply."""
    body = {"model": OLLAMA_MODEL, "messages": messages, "tools": tools, "stream": False}
    response = httpx.post(f"{OLLAMA_BASE_URL}/api/chat", json=body, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


if __name__ == "__main__":
    messages = [{"role": "user", "content": "What tasks does Sara have?"}]

    # 1. ask: the model replies with a request for a tool
    reply = chat(messages, [SEARCH_TASKS_TOOL])
    assistant_message = reply["message"]
    messages.append(assistant_message)
    call = assistant_message["tool_calls"][0]["function"]  # step 2 only handles the first request
    print("model asked for:", call["name"], call["arguments"])

    # 2. run the tool ourselves and put its result in the conversation
    result = search_tasks(**call["arguments"])
    print("tool returned:", result)
    messages.append({"role": "tool", "tool_name": call["name"], "content": json.dumps(result)})

    # 3. ask again with the whole conversation: now the model can answer in words
    final = chat(messages, [SEARCH_TASKS_TOOL])
    print("final answer:", final["message"]["content"])
