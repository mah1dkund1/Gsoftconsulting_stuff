"""The tools the AI may ask for. The AI only asks; this code checks the request and calls the engine."""

from pydantic import BaseModel, ConfigDict, ValidationError

from game.engine import Game, GameError
from game.schemas import Case

# Other names the player or the AI may use for a place.
PLACE_NAMES = {
    "chhat": "rooftop",
    "kuan": "courtyard_well",
    "well": "courtyard_well",
    "tehkhana": "basement",
    "bawarchi_khana": "kitchen",
}


def clean_place(text: str) -> str:
    """Turn "Bawarchi Khana" into "kitchen". An unknown name is passed on, and the engine refuses it."""
    place = text.strip().lower().replace(" ", "_")
    return PLACE_NAMES.get(place, place)


class SearchLocationArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location_id: str


def build_tools(case: Case) -> list[dict]:
    """The description of each tool, in the format Ollama expects."""
    return [
        {
            "type": "function",
            "function": {
                "name": "search_location",
                "description": "Search one place in the haveli for clues.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location_id": {"type": "string", "enum": [location.id for location in case.locations]},
                    },
                    "required": ["location_id"],
                },
            },
        }
    ]


def run_tool(game: Game, name: str, arguments: dict) -> dict:
    """Run one request from the AI. A bad request gives an error the AI can read, not a crash."""
    if name != "search_location":
        return {"error": f"There is no tool called '{name}'."}
    try:
        args = SearchLocationArgs.model_validate(arguments)
        return game.search_location(clean_place(args.location_id))
    except ValidationError:
        return {"error": "search_location needs exactly one argument: location_id, as text."}
    except GameError as error:
        places = ", ".join(location.id for location in game.case.locations)
        return {"error": f"{error} The places are: {places}."}
