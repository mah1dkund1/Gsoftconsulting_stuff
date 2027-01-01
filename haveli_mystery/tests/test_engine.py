"""Every rule of the game, tested without any AI."""

import json

import pytest

from game.engine import Game, GameError, Status


def test_search_finds_the_clues_and_uses_one_oil(game: Game):
    result = game.search_location("kitchen")
    assert [clue["id"] for clue in result["clues"]] == ["burnt_property_paper", "land_letter"]
    assert game.found == {"burnt_property_paper", "land_letter"}
    assert game.oil_left == 15


def test_search_does_not_give_away_the_close_up(game: Game):
    result = json.dumps(game.search_location("kitchen"))
    assert "payable in Dubai" not in result


def test_examine_shows_the_close_up_and_uses_one_oil(game: Game):
    game.search_location("kitchen")
    assert "payable in Dubai" in game.examine_evidence("burnt_property_paper")["text"]
    assert game.oil_left == 14


def test_question_uses_oil_every_time(game: Game):
    game.question_suspect("nephew")
    game.question_suspect("nephew")
    assert game.oil_left == 14


def test_check_alibi_shows_the_truth_and_uses_one_oil(game: Game):
    assert "Wi-Fi died" in game.check_alibi("nephew")["result"]
    assert game.oil_left == 15


def test_repeating_search_examine_or_check_is_free(game: Game):
    for _ in range(2):
        game.search_location("kitchen")
        game.examine_evidence("land_letter")
        game.check_alibi("khansama")
    assert game.oil_left == 13


@pytest.mark.parametrize("move", ["search_location", "examine_evidence", "question_suspect", "check_alibi", "accuse"])
def test_unknown_names_are_refused_and_free(game: Game, move: str):
    with pytest.raises(GameError, match="jinn"):
        getattr(game, move)("jinn")
    assert game.oil_left == 16
    assert game.pending_accusation is None


def test_hidden_clue_gives_the_same_error_as_a_made_up_one(game: Game):
    with pytest.raises(GameError) as hidden:
        game.examine_evidence("broken_bolt")
    with pytest.raises(GameError) as made_up:
        game.examine_evidence("ghost")
    assert str(hidden.value).replace("broken_bolt", "ghost") == str(made_up.value)
    assert game.oil_left == 16


def test_without_oil_new_moves_are_refused_and_change_nothing(game: Game):
    game.search_location("kitchen")
    game.oil_left = 0
    with pytest.raises(GameError, match="out of oil"):
        game.search_location("basement")
    with pytest.raises(GameError, match="out of oil"):
        game.examine_evidence("land_letter")
    with pytest.raises(GameError, match="out of oil"):
        game.question_suspect("phuppo")
    with pytest.raises(GameError, match="out of oil"):
        game.check_alibi("phuppo")
    assert game.found == {"burnt_property_paper", "land_letter"}
    assert game.examined == set()
    assert game.alibis_checked == set()
    assert game.oil_left == 0
    assert game.status == Status.PLAYING


def test_without_oil_you_can_still_accuse(game: Game):
    game.oil_left = 0
    game.accuse("nephew")
    assert game.confirm_accusation() == Status.WON


def test_accusing_alone_does_not_end_the_game_or_hint(game: Game):
    right = game.accuse("nephew")
    wrong = game.accuse("phuppo")
    assert game.status == Status.PLAYING
    assert right == {"suspect": "Shehryar", "needs_confirmation": True}
    assert wrong == {"suspect": "Naseem", "needs_confirmation": True}


@pytest.mark.parametrize(
    ("suspect", "expected"),
    [("nephew", Status.WON), ("phuppo", Status.LOST), ("chowkidar", Status.LOST), ("khansama", Status.LOST)],
)
def test_confirming_decides_the_game(game: Game, suspect: str, expected: Status):
    game.accuse(suspect)
    assert game.confirm_accusation() == expected
    assert game.status == expected


def test_confirm_needs_an_accusation(game: Game):
    with pytest.raises(GameError, match="not accused"):
        game.confirm_accusation()


def test_a_cancelled_accusation_cannot_be_confirmed(game: Game):
    game.accuse("phuppo")
    game.cancel_accusation()
    with pytest.raises(GameError, match="not accused"):
        game.confirm_accusation()


def test_nothing_works_after_the_game_is_over(game: Game):
    game.accuse("phuppo")
    game.confirm_accusation()
    for move in [game.search_location, game.examine_evidence, game.question_suspect, game.check_alibi, game.accuse]:
        with pytest.raises(GameError, match="over"):
            move("nephew")
    for move in [game.confirm_accusation, game.cancel_accusation]:
        with pytest.raises(GameError, match="over"):
            move()
    assert game.status == Status.LOST


def test_solution_is_only_revealed_after_the_end(game: Game):
    with pytest.raises(GameError, match="not closed"):
        game.reveal_solution()
    game.accuse("phuppo")
    game.confirm_accusation()
    assert game.reveal_solution()["culprit"] == "Shehryar"
