"""Errors the client may see. `message` is safe to return; provider details only go to the logs."""


class ExtractionError(Exception):
    status_code = 502
    code = "extraction_failed"
    message = "Could not extract tasks."


class InvalidModelOutput(ExtractionError):
    code = "invalid_model_output"
    message = "The model did not return a valid result. Please try again."


class ProviderError(ExtractionError):
    code = "provider_error"
    message = "The language model provider returned an error."

    def __init__(self, detail: str = "", retry_after: float | None = None):
        super().__init__(detail or self.message)
        self.retry_after = retry_after


class TransientProviderError(ProviderError):
    """Worth retrying: a 5xx answer or a network failure."""


class RateLimited(TransientProviderError):
    status_code = 503
    code = "rate_limited"
    message = "The language model is busy. Please try again shortly."


class ProviderTimeout(TransientProviderError):
    status_code = 504
    code = "provider_timeout"
    message = "The language model took too long to answer."
