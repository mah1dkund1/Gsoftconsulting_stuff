"""Each tool reaches the right engine move, and bad requests come back as errors that cost nothing."""

import pytest

from game.engine import Game, Status
from game.tools import TOOLS, build_tools, run_tool


def test_search(game: Game):
    assert run_tool(game, "search_location", {"location_id": "kitchen"})["location"] == "The kitchen"
    assert game.searched == {"kitchen"}


def test_examine(game: Game):
    game.search_location("kitchen")
    result = run_tool(game, "examine_evidence", {"clue_id": "Burnt Property Paper"})
    assert "payable in Dubai" in result["text"]


def test_question(game: Game):
    result = run_tool(game, "question_suspect", {"suspect_id": "nephew", "question": "Where were you?"})
    assert "WhatsApp" in result["reply"]
    assert game.oil_left == 15


def test_check_alibi(game: Game):
    assert "Wi-Fi died" in run_tool(game, "check_alibi", {"suspect_id": "nephew"})["result"]


def test_accusing_only_asks_for_confirmation(game: Game):
    result = run_tool(game, "make_accusation", {"suspect_id": "nephew"})
    assert result == {"suspect": "Shehryar", "needs_confirmation": True}
    assert game.status == Status.PLAYING


def test_there_is_no_tool_that_confirms_or_reveals(game: Game):
    assert set(TOOLS) == {"search_location", "examine_evidence", "question_suspect", "check_alibi", "make_accusation"}
    game.accuse("phuppo")
    for name in ["confirm_accusation", "reveal_solution"]:
        assert "no tool" in run_tool(game, name, {})["error"]
    assert game.status == Status.PLAYING


@pytest.mark.parametrize(
    ("name", "suspect"), [("Shehryar", "nephew"), ("cook", "khansama"), ("Naseem", "phuppo"), ("RAFIQ", "chowkidar")]
)
def test_other_names_for_suspects_are_understood(game: Game, name: str, suspect: str):
    run_tool(game, "make_accusation", {"suspect_id": name})
    assert game.pending_accusation == suspect


@pytest.mark.parametrize(
    ("name", "arguments", "expected"),
    [
        ("examine_evidence", {"clue_id": "broken_bolt"}, "not found"),
        ("question_suspect", {"suspect_id": "jinn", "question": "Who are you?"}, "no suspect"),
        ("question_suspect", {"suspect_id": "nephew", "question": "  "}, "suspect_id, question"),
        ("question_suspect", {"suspect_id": "nephew"}, "suspect_id, question"),
        ("check_alibi", {"suspect_id": 7}, "suspect_id"),
        ("make_accusation", {"suspect_id": "nephew", "confirmed": True}, "suspect_id"),
    ],
)
def test_bad_requests_are_errors_and_free(game: Game, name: str, arguments: dict, expected: str):
    assert expected in run_tool(game, name, arguments)["error"]
    assert game.oil_left == 16
    assert game.pending_accusation is None


def test_no_oil_is_an_error_not_a_crash(game: Game):
    game.oil_left = 0
    assert "out of oil" in run_tool(game, "search_location", {"location_id": "kitchen"})["error"]


def test_the_ai_sees_every_tool_and_the_valid_choices(game: Game):
    functions = {tool["function"]["name"]: tool["function"]["parameters"] for tool in build_tools(game.case)}
    assert set(functions) == set(TOOLS)
    assert "jinn" not in functions["check_alibi"]["properties"]["suspect_id"]["enum"]
    assert functions["question_suspect"]["required"] == ["suspect_id", "question"]
    assert "enum" not in functions["examine_evidence"]["properties"]["clue_id"]  # a list would give away hidden clues
