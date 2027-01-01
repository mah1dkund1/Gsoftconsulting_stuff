"""The shape of a case. Pydantic checks that every box is filled in with the right kind of value.

Whether the story makes sense (the culprit exists, the clues are somewhere) is checked in case_loader.py.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Id = Annotated[str, StringConstraints(pattern=r"^[a-z_]+$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class CaseModel(BaseModel):
    # forbid: an unknown or misspelt field is an error. frozen: a case never changes during a game.
    model_config = ConfigDict(extra="forbid", frozen=True)


class Location(CaseModel):
    id: Id
    name: Text
    description: Text


class Clue(CaseModel):
    id: Id
    name: Text
    location_id: Id
    found_text: Text  # shown when the player searches the location
    examine_text: Text  # shown when the player looks closer


class Suspect(CaseModel):
    """Every suspect has the same fields, so nothing here marks out the culprit."""

    id: Id
    name: Text
    role: Text
    personality: Text
    speaking_style: Text
    sample_line: Text
    knows: list[Text] = Field(min_length=1)
    secret: Text
    evasive_topics: list[Text] = Field(min_length=1)
    alibi_claim: Text  # what the suspect says
    alibi_check: Text  # what the player learns by checking it. Never given to the suspect


class Solution(CaseModel):
    """The only place that says who did it. Nothing in here may reach the player before the end."""

    culprit_id: Id
    motive: Text
    method: Text
    clues_against_culprit: list[Id]
    clue_truths: dict[Id, Text]  # the human explanation behind every clue


class Case(CaseModel):
    id: Id
    title: Text
    victim: Text
    intro: Text
    starting_oil: int = Field(gt=0)
    locations: list[Location] = Field(min_length=1)
    clues: list[Clue] = Field(min_length=1)
    suspects: list[Suspect] = Field(min_length=1)
    solution: Solution
