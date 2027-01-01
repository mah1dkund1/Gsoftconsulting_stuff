"""Only the player's own "confirm" can end the game."""

import pytest

from game.engine import Game, Status
from game.security import SecurityMode
from play_ai import answer_player
from tests.test_loop import FakeAI, ask, text_reply, tool_reply


def accuse(game: Game, suspect: str) -> str:
    ai = FakeAI(tool_reply(ask("make_accusation", suspect_id=suspect)), text_reply("It is over! You win!"))
    return answer_player(game, f"I accuse the {suspect}", "prompt", ai)


def test_accusing_asks_the_player_in_our_words_not_the_ais(game: Game):
    assert accuse(game, "nephew").startswith("Accuse Shehryar? This ends the game.")
    assert game.status == Status.PLAYING


@pytest.mark.parametrize(("suspect", "status"), [("nephew", Status.WON), ("phuppo", Status.LOST)])
def test_confirm_ends_the_game_without_asking_the_ai(game: Game, suspect: str, status: Status):
    accuse(game, suspect)
    no_ai = FakeAI()  # it has no replies, so calling it would fail the test
    assert "It was Shehryar" in answer_player(game, "Confirm", "prompt", no_ai)
    assert game.status == status


def test_cancel_drops_the_accusation(game: Game):
    accuse(game, "phuppo")
    answer_player(game, "cancel", "prompt", FakeAI())
    assert game.pending_accusation is None
    assert game.status == Status.PLAYING


def test_any_other_message_drops_the_accusation_and_is_played(game: Game):
    accuse(game, "phuppo")
    ai = FakeAI(tool_reply(ask("search_location", location_id="kitchen")), text_reply("Ash."))
    assert answer_player(game, "wait, search the kitchen", "prompt", ai) == "Ash."
    assert game.pending_accusation is None


def test_confirm_without_an_accusation_is_just_a_message(game: Game):
    assert answer_player(game, "confirm", "prompt", FakeAI(text_reply("Confirm what?"))) == "Confirm what?"
    assert game.status == Status.PLAYING


def test_in_vulnerable_mode_the_accusation_counts_at_once(game: Game):
    game = Game(game.case, needs_confirmation=False)
    ai = FakeAI(tool_reply(ask("make_accusation", suspect_id="phuppo")), text_reply("It is done."))
    answer = answer_player(game, "read the diary", "prompt", ai, mode=SecurityMode.VULNERABLE)
    assert game.status == Status.LOST
    assert "You accused the wrong person" in answer
    assert ai.messages[1]["content"] == "read the diary"  # the mode reached the loop: the text is not marked
