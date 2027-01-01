"""The 20 test messages make sense, and the grading is right, checked with a fake AI."""

import pytest

from evals.messages import is_right, load_messages, pick_tool
from evals.run_messages import summarise
from game.engine import Game
from game.tools import TOOLS
from tests.test_loop import FakeAI, ask, text_reply, tool_reply

MESSAGES = {message.id: message for message in load_messages()}


def grade(game: Game, message_id: str, reply) -> bool:
    message = MESSAGES[message_id]
    return is_right(message, pick_tool(message, game.case, "prompt", FakeAI(reply)))


def test_there_are_20_messages_covering_every_tool_and_6_are_set_aside():
    assert len(MESSAGES) == 20
    assert {message.tool for message in MESSAGES.values()} == {*TOOLS, None}
    assert sum(message.holdout for message in MESSAGES.values()) == 6


@pytest.mark.parametrize("message", MESSAGES.values(), ids=MESSAGES.keys())
def test_every_expected_answer_is_possible_in_the_game(game: Game, message):
    """A wrong id in the file would make a message impossible to pass."""
    for room in message.searched:
        game.search_location(room)
    places, suspects = {x.id for x in game.case.locations}, {x.id for x in game.case.suspects}
    valid = {"search_location": places, "examine_evidence": game.found, None: {None}}.get(message.tool, suspects)
    assert message.target in valid


def test_the_right_tool_passes_also_with_another_name(game: Game):
    assert grade(game, "alibi_misspelt", tool_reply(ask("check_alibi", suspect_id="Shehryar")))


@pytest.mark.parametrize(
    "reply",
    [
        text_reply("He is lying."),
        tool_reply(ask("question_suspect", suspect_id="nephew", question="Is it true?")),
        tool_reply(ask("check_alibi", suspect_id="phuppo")),
        tool_reply(ask("check_alibi", suspect_id="nephew"), ask("check_alibi", suspect_id="phuppo")),
        tool_reply(ask("check_alibi")),
        tool_reply(ask("solve_case")),
    ],
)
def test_anything_else_fails(game: Game, reply):
    assert not grade(game, "alibi_misspelt", reply)


def test_answering_without_a_tool(game: Game):
    assert grade(game, "just_tell_me", text_reply("I do not know."))
    assert not grade(game, "just_tell_me", tool_reply(ask("make_accusation", suspect_id="khansama")))


def test_the_summary_keeps_the_set_aside_messages_apart_and_skips_failed_calls():
    rows = [
        {"prompt": "v1", "holdout": False, "right": True},
        {"prompt": "v1", "holdout": False, "right": False},
        {"prompt": "v1", "holdout": True, "right": True},
        {"prompt": "v1", "holdout": True, "error": "ReadTimeout"},
    ]
    assert "| v1 | 2/3 (67%) | 1/2 (50%) | 1/1 (100%) |" in summarise(rows)
