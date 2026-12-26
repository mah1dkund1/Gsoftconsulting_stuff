"""Lab 2: a tool-calling loop written by hand, talking to a local model through Ollama.

Run: python tool_loop.py
Needs Ollama running with llama3.2:3b.
"""

import os

OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")

if __name__ == "__main__":
    print(f"Ollama at {OLLAMA_BASE_URL}, model {OLLAMA_MODEL}")
