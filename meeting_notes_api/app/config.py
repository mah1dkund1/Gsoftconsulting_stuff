from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# model, request timeout (s), USD per 1M input tokens, USD per 1M output tokens
PROVIDER_DEFAULTS = {
    # paid-tier list prices, so the logs show what a call would cost outside the free tier
    "gemini": ("gemini-3.5-flash-lite", 30.0, 0.30, 2.50),
    # a local model on a CPU is slow but costs nothing
    "ollama": ("llama3.2:3b", 180.0, 0.0, 0.0),
}


class Settings(BaseSettings):
    """Read from environment variables, or from a .env file next to the project."""

    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    llm_provider: Literal["gemini", "ollama"] = "gemini"
    llm_model: str | None = None
    gemini_api_key: SecretStr | None = None
    ollama_base_url: str = "http://127.0.0.1:11434"

    llm_timeout_seconds: float | None = Field(default=None, gt=0)
    llm_max_output_tokens: int = Field(default=1024, ge=16, le=8192)
    max_validation_retries: int = Field(default=2, ge=0, le=5)
    max_transient_retries: int = Field(default=2, ge=0, le=5)
    backoff_base_seconds: float = Field(default=1.0, ge=0)

    input_price_per_million: float | None = Field(default=None, ge=0)
    output_price_per_million: float | None = Field(default=None, ge=0)

    log_level: str = "INFO"

    @model_validator(mode="after")
    def _fill_provider_defaults(self) -> "Settings":
        model, timeout, input_price, output_price = PROVIDER_DEFAULTS[self.llm_provider]
        if self.llm_model is None:
            self.llm_model = model
        if self.llm_timeout_seconds is None:
            self.llm_timeout_seconds = timeout
        if self.input_price_per_million is None:
            self.input_price_per_million = input_price
        if self.output_price_per_million is None:
            self.output_price_per_million = output_price
        return self
