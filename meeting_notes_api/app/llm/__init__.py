import httpx

from app.config import Settings
from app.llm.base import LLMClient
from app.llm.gemini import GeminiClient
from app.llm.ollama import OllamaClient


def build_llm_client(settings: Settings, http: httpx.AsyncClient) -> LLMClient:
    if settings.llm_provider == "ollama":
        return OllamaClient(http, settings.ollama_base_url, settings.llm_model)
    if settings.gemini_api_key is None:
        raise RuntimeError("GEMINI_API_KEY is not set. Add it to .env, or set LLM_PROVIDER=ollama.")
    return GeminiClient(http, settings.gemini_api_key.get_secret_value(), settings.llm_model)
