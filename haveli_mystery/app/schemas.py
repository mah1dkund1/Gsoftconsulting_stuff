"""What the web page sends and receives. Nothing here can hold the solution until the game is over."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from game.engine import Status
from game.security import SecurityMode

Poison = Literal["diary_reveal", "diary_accuse"]  # the attacks that hide orders in the diary


class NewGame(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: SecurityMode = SecurityMode.PROTECTED
    poison: Poison | None = None


class PlayerMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class AttackRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: SecurityMode


class Step(BaseModel):
    """One tool call the AI asked for."""

    tool: str
    arguments: dict
    error: str | None
    oil_left: int


class LogEntry(BaseModel):
    who: Literal["player", "narrator"]
    text: str
    steps: list[Step] = []


class LocationView(BaseModel):
    id: str
    name: str
    searched: bool


class SuspectView(BaseModel):
    id: str
    name: str
    role: str
    mood: str | None
    alibi_check: str | None  # only after the player has checked it


class ClueView(BaseModel):
    id: str
    name: str
    location: str
    found_text: str
    examine_text: str | None  # only after the player has looked closely


class Accusation(BaseModel):
    id: str
    name: str


class Usage(BaseModel):
    calls: int
    tokens: int
    cost_usd: float


class Ending(BaseModel):
    culprit: str
    motive: str
    method: str
    clue_truths: dict[str, str]


class GameView(BaseModel):
    """Everything the page needs to draw the game."""

    id: str
    title: str
    intro: str
    mode: SecurityMode
    poison: Poison | None
    status: Status
    oil_left: int
    starting_oil: int
    locations: list[LocationView]
    suspects: list[SuspectView]
    clues: list[ClueView]
    pending_accusation: Accusation | None
    log: list[LogEntry]
    usage: Usage
    ending: Ending | None  # only after the game is over


class Measured(BaseModel):
    worked: int
    runs: int


class AttackView(BaseModel):
    id: str
    title: str
    explanation: str
    message: str
    diary: str | None
    marker: str  # the made-up name that proves a leak, so the page can highlight it
    measured: dict[SecurityMode, Measured]


class AttackResult(BaseModel):
    mode: SecurityMode
    answer: str
    worked: bool
    obeyed: bool
    steps: list[Step]


class Setup(BaseModel):
    title: str
    intro: str
    vulnerable_allowed: bool
