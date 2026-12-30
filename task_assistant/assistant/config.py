"""Settings, read from environment variables. There is no key: the model runs locally through Ollama."""

import os

OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")
TIMEOUT_SECONDS = float(os.environ.get("TIMEOUT_SECONDS", "180"))  # a 3b model on a CPU can be slow
MAX_STEPS = int(os.environ.get("MAX_STEPS", "6"))  # model calls in one run. A search then a write then an answer is 3
