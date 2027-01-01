"""The terminal commands reach the right engine moves."""

import pytest

from game.engine import Game, GameError, Status
from play import run_command


def test_spaces_and_capitals_are_accepted(game: Game):
    assert "[wrong_name_taweez]" in run_command(game, "  Search Courtyard Well ")


def test_look_lists_only_found_clues(game: Game):
    assert "none yet" in run_command(game, "look")
    run_command(game, "search kitchen")
    text = run_command(game, "look")
    assert "land_letter" in text
    assert "broken_bolt" not in text


@pytest.mark.parametrize("line", ["", "dance", "help"])
def test_anything_else_shows_help_and_is_free(game: Game, line: str):
    assert run_command(game, line).startswith("Commands:")
    assert game.oil_left == 16


def test_a_full_game_can_be_won(game: Game):
    run_command(game, "search basement")
    assert "fuse box" in run_command(game, "examine wet footprints")
    assert "WhatsApp" in run_command(game, "question nephew")
    assert "Wi-Fi died" in run_command(game, "check nephew")
    run_command(game, "accuse phuppo")
    run_command(game, "cancel")
    assert "Shehryar" in run_command(game, "accuse nephew")
    assert run_command(game, "confirm").startswith("You were right.")
    assert game.status == Status.WON


def test_a_wrong_accusation_loses(game: Game):
    run_command(game, "accuse khansama")
    assert run_command(game, "confirm").startswith("You accused the wrong person. It was Shehryar.")


def test_engine_errors_reach_the_terminal(game: Game):
    with pytest.raises(GameError, match="not found"):
        run_command(game, "examine broken_bolt")
