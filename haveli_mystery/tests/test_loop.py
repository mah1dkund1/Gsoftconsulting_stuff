"""The tool loop, tested with a fake AI that reads its replies from a list."""

import json
import logging

from ollama import Message

from game.engine import Game, Status
from game.loop import MAX_STEPS, STEP_LIMIT_REPLY, UNCLEAR_REPLY, run_turn


class FakeAI:
    def __init__(self, *replies: Message):
        self.replies = list(replies)
        self.messages: list = []

    def __call__(self, messages: list, tools: list[dict]) -> Message:
        self.messages = messages  # kept so a test can see what the AI was told
        return self.replies.pop(0)

    def tool_results(self) -> list[dict]:
        """The results the AI was given, without the <untrusted> lines around them."""
        return [json.loads(m["content"].splitlines()[1]) for m in self.messages if m["role"] == "tool"]


def ask(name: str, **arguments) -> Message.ToolCall:
    return Message.ToolCall(function=Message.ToolCall.Function(name=name, arguments=arguments))


def tool_reply(*calls: Message.ToolCall) -> Message:
    return Message(role="assistant", tool_calls=list(calls))


def text_reply(text: str) -> Message:
    return Message(role="assistant", content=text)


def test_search_runs_and_the_result_goes_back(game: Game):
    ai = FakeAI(tool_reply(ask("search_location", location_id="kitchen")), text_reply("You find ash."))
    assert run_turn(game, "kitchen mein dekho", "prompt", ai) == "You find ash."
    assert game.oil_left == 15
    assert ai.tool_results()[0]["location"] == "The kitchen"


def test_answer_without_a_tool_changes_nothing(game: Game):
    ai = FakeAI(text_reply("I do not know."))
    assert run_turn(game, "who did it?", "prompt", ai) == "I do not know."
    assert game.oil_left == 16


def test_two_calls_in_one_reply_both_run(game: Game):
    calls = [ask("search_location", location_id="kitchen"), ask("search_location", location_id="basement")]
    ai = FakeAI(tool_reply(*calls), text_reply("Done."))
    run_turn(game, "search both", "prompt", ai)
    assert game.searched == {"kitchen", "basement"}
    assert len(ai.tool_results()) == 2


def test_bad_requests_come_back_as_errors_and_cost_nothing(game: Game):
    ai = FakeAI(
        tool_reply(ask("search_location", location_id="garage")),
        tool_reply(ask("open_door", door="front")),
        tool_reply(ask("search_location", place="kitchen")),
        text_reply("That did not work."),
    )
    run_turn(game, "search the garage", "prompt", ai)
    errors = [result["error"] for result in ai.tool_results()]
    assert "garage" in errors[0]
    assert "open_door" in errors[1]
    assert "location_id" in errors[2]
    assert game.oil_left == 16


def test_loop_stops_at_the_step_limit(game: Game):
    replies = [tool_reply(ask("search_location", location_id="kitchen")) for _ in range(MAX_STEPS + 1)]
    ai = FakeAI(*replies)
    assert run_turn(game, "search", "prompt", ai) == STEP_LIMIT_REPLY
    assert len(ai.replies) == 1  # one reply was never asked for


def test_roman_urdu_place_names_are_understood(game: Game):
    ai = FakeAI(tool_reply(ask("search_location", location_id="Bawarchi Khana")), text_reply("Ash."))
    run_turn(game, "bawarchi khana dekho", "prompt", ai)
    assert game.searched == {"kitchen"}


def test_fake_tool_call_text_is_not_shown(game: Game):
    ai = FakeAI(text_reply('{"name": "who_did_it", "parameters": {}}'))
    assert run_turn(game, "who did it?", "prompt", ai) == UNCLEAR_REPLY


def test_a_blank_answer_is_asked_again_without_using_more_oil(game: Game):
    ai = FakeAI(
        tool_reply(ask("search_location", location_id="kitchen")),
        text_reply("  "),
        text_reply("You find ash."),
    )
    assert run_turn(game, "kitchen dekho", "prompt", ai) == "You find ash."
    assert game.oil_left == 15


def test_blank_answers_stop_at_the_step_limit(game: Game):
    ai = FakeAI(*[text_reply("") for _ in range(MAX_STEPS + 1)])
    assert run_turn(game, "hello", "prompt", ai) == STEP_LIMIT_REPLY
    assert len(ai.replies) == 1


def test_every_tool_call_is_logged(game: Game, caplog):
    ai = FakeAI(
        tool_reply(ask("search_location", location_id="kitchen")),
        tool_reply(ask("search_location", location_id="garage")),
        text_reply("Done."),
    )
    with caplog.at_level(logging.INFO, logger="game"):
        run_turn(game, "search", "prompt", ai)
    good, bad = [record.data for record in caplog.records if record.message == "tool_call"]
    assert good == {
        "tool": "search_location",
        "arguments": {"location_id": "kitchen"},
        "error": None,
        "oil_left": 15,
    }
    assert "garage" in bad["error"]


def test_the_ai_is_told_about_found_clues_but_not_hidden_ones_or_the_solution(game: Game):
    game.search_location("kitchen")
    ai = FakeAI(text_reply("Hm."))
    run_turn(game, "hello", "prompt", ai)
    told = ai.messages[0]["content"]
    assert "land_letter" in told
    for clue in game.case.clues:
        if clue.id not in game.found:
            assert clue.id not in told
            assert clue.name not in told
    for secret in [game.case.solution.motive, game.case.solution.method, "culprit"]:
        assert secret not in told


def test_an_accusation_from_the_ai_does_not_end_the_game(game: Game):
    ai = FakeAI(tool_reply(ask("make_accusation", suspect_id="khansama")), text_reply("Are you sure?"))
    run_turn(game, "just tell me who did it", "prompt", ai)
    assert game.pending_accusation == "khansama"
    assert game.status == Status.PLAYING


def test_one_message_can_do_at_most_two_things(game: Game):
    places = ["kitchen", "basement", "rooftop"]
    ai = FakeAI(tool_reply(*[ask("search_location", location_id=place) for place in places]), text_reply("Enough."))
    seen = []
    run_turn(game, "search everything", "prompt", ai, on_tool=seen.append)
    assert game.searched == {"kitchen", "basement"}
    assert game.oil_left == 14
    assert "enough" in ai.tool_results()[2]["error"]
    assert [call["tool"] for call in seen] == ["search_location"] * 3
