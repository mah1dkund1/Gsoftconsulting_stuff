from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExtractRequest(_Strict):
    notes: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]


class Task(_Strict):
    # no defaults: the model has to say null explicitly, a missing field is invalid
    title: NonBlank
    assignee: NonBlank | None
    due: NonBlank | None

    @field_validator("assignee", "due", mode="before")
    @classmethod
    def _null_text_is_null(cls, value):
        # small models sometimes write the text "null" instead of JSON null
        if isinstance(value, str) and value.strip().lower() == "null":
            return None
        return value


class ExtractionResult(_Strict):
    """Both the API response and the shape the model must produce."""

    tasks: list[Task]
