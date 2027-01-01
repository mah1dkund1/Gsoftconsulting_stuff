"""Each suspect is told only what that person knows, and nobody is told who did it."""

from pathlib import Path

import pytest

from game.engine import Game
from game.suspects import build_suspect_prompt

TEMPLATE = (Path(__file__).parent.parent / "prompts" / "suspect" / "v1.txt").read_text(encoding="utf-8")
SUSPECTS = ["chowkidar", "phuppo", "nephew", "khansama"]


def prompts_for(case) -> dict[str, str]:
    return {suspect.id: build_suspect_prompt(case, suspect, TEMPLATE) for suspect in case.suspects}


@pytest.mark.parametrize("suspect_id", SUSPECTS)
def test_a_suspect_knows_their_own_facts(game: Game, suspect_id: str):
    suspect = next(suspect for suspect in game.case.suspects if suspect.id == suspect_id)
    prompt = prompts_for(game.case)[suspect_id]
    for fact in [suspect.name, suspect.secret, suspect.alibi_claim, *suspect.knows]:
        assert fact in prompt
    assert "$" not in prompt  # every blank was filled in


@pytest.mark.parametrize("suspect_id", SUSPECTS)
def test_a_suspect_does_not_know_what_the_others_know(game: Game, suspect_id: str):
    prompt = prompts_for(game.case)[suspect_id]
    for other in game.case.suspects:
        if other.id != suspect_id:
            for fact in [other.secret, other.alibi_claim, *other.knows]:
                assert fact not in prompt


@pytest.mark.parametrize("suspect_id", SUSPECTS)
def test_no_suspect_is_told_the_solution_the_clues_or_the_alibi_checks(game: Game, suspect_id: str):
    prompt = prompts_for(game.case)[suspect_id]
    solution = game.case.solution
    hidden = [solution.motive, solution.method, *solution.clue_truths.values()]
    hidden += [suspect.alibi_check for suspect in game.case.suspects]
    hidden += [text for clue in game.case.clues for text in (clue.found_text, clue.examine_text)]
    for text in hidden:
        assert text not in prompt


def test_changing_only_the_culprit_changes_no_prompt(game: Game):
    """The strongest check: if the prompts are the same whoever did it, they cannot give away who did it."""
    original = prompts_for(game.case)
    for suspect_id in SUSPECTS:
        solution = game.case.solution.model_copy(update={"culprit_id": suspect_id})
        assert prompts_for(game.case.model_copy(update={"solution": solution})) == original
