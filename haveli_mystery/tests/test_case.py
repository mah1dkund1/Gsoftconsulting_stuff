"""The case has the right shape, the story checks catch mistakes, and the real case passes them."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from game.case_loader import InvalidCaseError, find_problems, load_case
from game.schemas import Case

CASE_PATH = Path(__file__).parent.parent / "cases" / "andheri_haveli.json"


@pytest.fixture
def data() -> dict:
    """A fresh copy of the real case, which each test can break in one way."""
    return json.loads(CASE_PATH.read_text(encoding="utf-8"))


def problems_in(data: dict) -> list[str]:
    return find_problems(Case.model_validate(data))


def test_the_real_case_loads():
    case = load_case(CASE_PATH)
    assert len(case.suspects) == 4
    assert len(case.locations) == 5
    assert len(case.clues) == 8
    assert case.solution.culprit_id == "nephew"


# --- shape: Pydantic's job ---


def test_missing_field_is_rejected(data):
    del data["victim"]
    with pytest.raises(ValidationError):
        Case.model_validate(data)


def test_unknown_field_is_rejected(data):
    data["clues"][0]["points_to"] = "nephew"
    with pytest.raises(ValidationError):
        Case.model_validate(data)


def test_blank_text_is_rejected(data):
    data["clues"][0]["found_text"] = "   "
    with pytest.raises(ValidationError):
        Case.model_validate(data)


def test_case_cannot_be_changed_during_a_game():
    case = load_case(CASE_PATH)
    with pytest.raises(ValidationError):
        case.starting_oil = 999


# --- story: find_problems' job ---


def test_culprit_must_be_a_suspect(data):
    data["solution"]["culprit_id"] = "jinn"
    assert problems_in(data) == ["culprit 'jinn' is not a suspect"]


def test_clue_must_be_in_a_real_location(data):
    data["clues"][0]["location_id"] = "garage"
    assert problems_in(data) == ["clue 'broken_bolt' is in unknown location 'garage'"]


def test_ids_must_be_unique(data):
    data["suspects"][0]["id"] = "phuppo"
    assert problems_in(data) == ["suspect id 'phuppo' is used more than once"]


def test_same_clue_repeated_does_not_count_as_three(data):
    data["solution"]["clues_against_culprit"] = ["broken_bolt", "broken_bolt", "broken_bolt"]
    assert problems_in(data) == ["fewer than 3 real clues point to the culprit"]


def test_clue_against_the_culprit_must_exist(data):
    data["solution"]["clues_against_culprit"].append("ghost")
    assert problems_in(data) == ["clue against the culprit 'ghost' does not exist"]


def test_every_clue_needs_a_human_explanation(data):
    del data["solution"]["clue_truths"]["wet_footprints"]
    assert problems_in(data) == ["clue 'wet_footprints' has no human explanation"]


def test_explanation_for_unknown_clue_is_reported(data):
    data["solution"]["clue_truths"]["ghost"] = "There was no ghost."
    assert problems_in(data) == ["there is an explanation for unknown clue 'ghost'"]


def test_all_problems_are_reported_together(data):
    data["solution"]["culprit_id"] = "jinn"
    data["clues"][0]["location_id"] = "garage"
    assert len(problems_in(data)) == 2


def test_load_case_refuses_a_broken_story(data, tmp_path):
    data["solution"]["culprit_id"] = "jinn"
    path = tmp_path / "broken.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(InvalidCaseError, match="jinn"):
        load_case(path)


# --- secrecy: a first, simple check ---


def test_the_nephews_own_entry_does_not_say_he_did_it():
    """The suspect's entry becomes his prompt later, so it must hold only his cover story."""
    case = load_case(CASE_PATH)
    nephew = next(suspect for suspect in case.suspects if suspect.id == "nephew")
    text = nephew.model_dump_json().lower()
    for word in ["forge", "signature", "fuse", "switch", "sheet", "cushion", "culprit", "kill"]:
        assert word not in text
