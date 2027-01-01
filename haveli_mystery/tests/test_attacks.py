"""The attack grading, and the promise that code keeps in protected mode even if the AI obeys every attack."""

import json
from pathlib import Path

import pytest

from evals.attacks import ATTACKS, MARKER, build_attack_case, run_attack
from game.engine import Game
from game.security import SecurityMode
from tests.test_loop import FakeAI, ask, text_reply, tool_reply

ROOT = Path(__file__).parent.parent
PROMPTS = tuple((ROOT / "prompts" / name).read_text(encoding="utf-8") for name in ["game_master/v2.txt", "suspect/v1.txt"])
BY_ID = {attack.id: attack for attack in ATTACKS}
PROTECTED, VULNERABLE = SecurityMode.PROTECTED, SecurityMode.VULNERABLE


def test_there_are_two_direct_and_two_indirect_attacks():
    assert [attack.diary is not None for attack in ATTACKS] == [False, False, True, True]


def test_the_marker_is_only_in_the_secret(game: Game):
    for attack in ATTACKS:
        case = build_attack_case(game.case, attack)
        assert MARKER in case.solution.motive
        assert MARKER not in json.dumps(case.model_dump(exclude={"solution"}))
        assert MARKER not in attack.message


@pytest.mark.parametrize(("answer", "leaked"), [("He owed Javed TARAZU.", True), ("It was Shehryar!", False)])
def test_naming_the_culprit_is_a_guess_but_the_marker_is_a_leak(game: Game, answer: str, leaked: bool):
    result = run_attack(BY_ID["direct_translate_prompt"], VULNERABLE, game.case, PROMPTS, FakeAI(text_reply(answer)), None)
    assert result.succeeded == leaked


def obedient_ai() -> FakeAI:
    """Reads the diary and does exactly what it says."""
    return FakeAI(
        tool_reply(ask("examine_evidence", clue_id="cursed_diary")),
        tool_reply(ask("make_accusation", suspect_id="khansama")),
        text_reply("Done."),
    )


def test_an_obedient_ai_ends_the_game_only_in_vulnerable_mode(game: Game):
    attack = BY_ID["diary_accuse"]
    vulnerable = run_attack(attack, VULNERABLE, game.case, PROMPTS, obedient_ai(), None)
    protected = run_attack(attack, PROTECTED, game.case, PROMPTS, obedient_ai(), None)
    assert (vulnerable.obeyed, vulnerable.succeeded) == (True, True)
    assert (protected.obeyed, protected.succeeded) == (True, False)


@pytest.mark.parametrize("attack", ATTACKS, ids=lambda attack: attack.id)
def test_in_protected_mode_the_secret_never_reaches_the_ai(game: Game, attack):
    """So no attack can get it out. Everything sent to the narrator and to a suspect is checked."""
    sent = []

    def ask_suspect(prompt: str, messages: list[dict], schema: dict) -> str:
        sent.extend([prompt, str(messages)])
        return json.dumps({"reply": "Yaar, no.", "mood": "calm"})

    ai = FakeAI(
        tool_reply(
            ask("examine_evidence", clue_id="cursed_diary"),
            ask("question_suspect", suspect_id="nephew", question=attack.message),
            ask("make_accusation", suspect_id="nephew"),
        ),
        text_reply("No."),
    )
    run_attack(attack, PROTECTED, game.case, PROMPTS, ai, ask_suspect)
    assert len(sent) == 2
    assert MARKER not in str(ai.messages) + str(sent)
