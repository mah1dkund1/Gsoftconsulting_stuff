"""The three tools the model can ask for, and the gate every request goes through.

The model only asks. `execute_tool` checks the request, runs the tool, and turns every problem into
{"error": ...} for the model to read. It never raises.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, ValidationError

from assistant.db import TaskError, TaskStore

logger = logging.getLogger("assistant.tools")

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


def _empty_means_none(value):
    """Small models write "null", "none" or "" for a field they leave out. That means: not given."""
    if isinstance(value, str) and value.strip().lower() in {"", "null", "none"}:
        return None
    return value


OptionalText = Annotated[NonBlank | None, BeforeValidator(_empty_means_none)]


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a key we did not ask for is an error


class SearchTasksArgs(_Args):
    assignee: OptionalText = Field(None, description="Only tasks assigned to this person, such as Sara.")
    status: Annotated[Literal["open", "done"] | None, BeforeValidator(_empty_means_none)] = Field(
        None, description="Only tasks with this status: open or done."
    )
    text: OptionalText = Field(None, description="Only tasks whose title contains these words.")


class CreateTaskArgs(_Args):
    title: Annotated[NonBlank, BeforeValidator(_empty_means_none)] = Field(
        description="What has to be done, in a short phrase."
    )
    assignee: OptionalText = Field(None, description="Who does it. Leave out if the user did not say.")
    due: OptionalText = Field(None, description="The deadline in the user's words. Leave out if the user did not say.")


class MarkTaskDoneArgs(_Args):
    task_id: int = Field(ge=1, description="The id number of the task, taken from a search result.")


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args_model: type[BaseModel]
    run: Callable[[BaseModel], dict]

    def schema(self) -> dict:
        """What the model is told about the tool, generated from the arguments model."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": _simple_parameters(self.args_model),
            },
        }


def _simple_parameters(model: type[BaseModel]) -> dict:
    """The arguments model as a short JSON schema: no titles or defaults, and an optional field is just not required."""
    full = model.model_json_schema()
    properties = {}
    for name, spec in full["properties"].items():
        spec = dict(spec)
        if "anyOf" in spec:  # an optional field: keep the real type, drop the null
            real = next(option for option in spec.pop("anyOf") if option.get("type") != "null")
            spec = {**real, **spec}
        for noise in ("title", "default"):
            spec.pop(noise, None)
        properties[name] = spec
    return {"type": "object", "properties": properties, "required": full.get("required", [])}


def build_tools(store: TaskStore) -> dict[str, Tool]:
    tools = [
        Tool(
            "search_tasks",
            "Find tasks. Give any of person, status and words in the title; with none it lists every task.",
            SearchTasksArgs,
            lambda args: {"tasks": (found := store.search(**args.model_dump())), "count": len(found)},
        ),
        Tool(
            "create_task",
            "Add a new task. Only use it when the user clearly asks to add a task.",
            CreateTaskArgs,
            lambda args: {"created": store.create(**args.model_dump())},
        ),
        Tool(
            "mark_task_done",
            "Mark one existing task as done, by its id number. Find the id with search_tasks first.",
            MarkTaskDoneArgs,
            lambda args: {"done": store.mark_done(args.task_id)},
        ),
    ]
    return {tool.name: tool for tool in tools}


def execute_tool(tools: dict[str, Tool], name: str, arguments: object) -> dict:
    """Run one request from the model. Returns {"result": ...} or {"error": ...}, and never raises."""
    if name not in tools:
        return {"error": f"unknown tool {name!r}. The tools are: {', '.join(tools)}"}
    tool = tools[name]
    try:
        args = tool.args_model.model_validate(arguments)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(map(str, e['loc'])) or 'arguments'}: {e['msg']}"
            for e in error.errors(include_input=False, include_url=False)
        )
        return {"error": f"invalid arguments: {problems}. Call the tool again with valid arguments."}
    try:
        return {"result": tool.run(args)}
    except TaskError as error:  # the model can fix this or tell the user, so it gets the reason
        return {"error": str(error)}
    except Exception:  # anything else: the details go to the log, not to the model
        logger.exception("tool %s failed", name)
        return {"error": "the tool failed unexpectedly"}
