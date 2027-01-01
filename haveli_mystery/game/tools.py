"""The tools the AI may ask for. The AI only asks; this code checks the request and calls the engine."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

import httpx
from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints, ValidationError

from game.engine import Game, GameError
from game.schemas import Case
from game.suspects import Suspects

# Other names the player or the AI may use, and the id each one stands for.
OTHER_NAMES = {
    "chhat": "rooftop",
    "kuan": "courtyard_well",
    "well": "courtyard_well",
    "tehkhana": "basement",
    "bawarchi_khana": "kitchen",
    "rafiq": "chowkidar",
    "watchman": "chowkidar",
    "naseem": "phuppo",
    "aunt": "phuppo",
    "shehryar": "nephew",
    "nazir": "khansama",
    "cook": "khansama",
}


def clean_id(text: str) -> str:
    """Turn "Bawarchi Khana" into "kitchen". An unknown name is passed on, and the engine refuses it."""
    name = text.strip().lower().replace(" ", "_")
    return OTHER_NAMES.get(name, name)


GameId = Annotated[str, AfterValidator(clean_id)]


class ToolArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LocationArgs(ToolArgs):
    location_id: GameId


class ClueArgs(ToolArgs):
    clue_id: GameId


class SuspectArgs(ToolArgs):
    suspect_id: GameId


class QuestionArgs(ToolArgs):
    suspect_id: GameId
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def ask_suspect(game: Game, args: QuestionArgs, suspects: Suspects | None) -> dict:
    """The engine checks the move and takes the oil, then the suspect's own AI call answers."""
    result = game.question_suspect(args.suspect_id)
    if suspects is None:
        return result  # no AI for the suspects: the written alibi
    try:
        answer = suspects.answer(args.suspect_id, args.question)
    except httpx.HTTPError:
        game.give_back_oil()
        raise
    return {"suspect": result["suspect"], **answer.model_dump()}


@dataclass(frozen=True)
class Tool:
    description: str
    args: type[ToolArgs]
    run: Callable  # takes the game, the checked arguments and the suspects


TOOLS = {
    "search_location": Tool(
        "Search one place in the haveli for clues.",
        LocationArgs,
        lambda game, args, suspects: game.search_location(args.location_id),
    ),
    "examine_evidence": Tool(
        "Look closely at, or read, one clue that was already found.",
        ClueArgs,
        lambda game, args, suspects: game.examine_evidence(args.clue_id),
    ),
    "question_suspect": Tool(
        "Ask one suspect a question.",
        QuestionArgs,
        ask_suspect,
    ),
    "check_alibi": Tool(
        "Check whether one suspect's alibi is true.",
        SuspectArgs,
        lambda game, args, suspects: game.check_alibi(args.suspect_id),
    ),
    # only notes the name: there is no tool for confirming, so the AI cannot end the game
    "make_accusation": Tool(
        "Accuse one suspect of the murder. Only when the player clearly accuses them.",
        SuspectArgs,
        lambda game, args, suspects: game.accuse(args.suspect_id),
    ),
}


def build_tools(case: Case) -> list[dict]:
    """The description of each tool, in the format Ollama expects."""
    choices = {
        "location_id": [location.id for location in case.locations],
        "suspect_id": [suspect.id for suspect in case.suspects],
    }
    tools = []
    for name, tool in TOOLS.items():
        properties = {}
        for field in tool.args.model_fields:
            properties[field] = {"type": "string"}
            if field in choices:
                properties[field]["enum"] = choices[field]
        parameters = {"type": "object", "properties": properties, "required": list(properties)}
        function = {"name": name, "description": tool.description, "parameters": parameters}
        tools.append({"type": "function", "function": function})
    return tools


def run_tool(game: Game, name: str, arguments: dict, suspects: Suspects | None = None) -> dict:
    """Run one request from the AI. A bad request gives an error the AI can read, not a crash."""
    if name not in TOOLS:
        return {"error": f"There is no tool called '{name}'."}
    tool = TOOLS[name]
    try:
        return tool.run(game, tool.args.model_validate(arguments), suspects)
    except ValidationError:
        return {"error": f"{name} needs exactly these arguments, as text: {', '.join(tool.args.model_fields)}."}
    except GameError as error:
        return {"error": str(error)}
