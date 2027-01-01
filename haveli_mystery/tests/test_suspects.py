"""Each suspect is told only what that person knows, and nobody is told who did it."""

import json
from pathlib import Path

import httpx
import pytest

from game.engine import Game
from game.suspects import FALLBACK, Suspects, build_suspect_prompt
from game.tools import run_tool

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


# --- asking questions, with a fake AI ---


class FakeAsk:
    """Hands out its replies one at a time, and keeps what it was sent."""

    def __init__(self, *replies: str | Exception):
        self.replies = list(replies)
        self.sent: list[tuple[str, list[dict]]] = []

    def __call__(self, prompt: str, messages: list[dict], schema: dict) -> str:
        self.sent.append((prompt, messages))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def says(reply: str, mood: str = "calm") -> str:
    return json.dumps({"reply": reply, "mood": mood})


def test_a_good_answer_comes_back_checked(game: Game):
    answer = Suspects(game.case, TEMPLATE, FakeAsk(says("In bed, beta.", "amused"))).answer("phuppo", "Where were you?")
    assert (answer.reply, answer.mood) == ("In bed, beta.", "amused")


@pytest.mark.parametrize("bad", ["In bed, beta.", says("In bed.", "hungry"), says("  "), '{"mood": "calm"}'])
def test_a_bad_answer_is_sent_back_with_the_problem(game: Game, bad: str):
    ask = FakeAsk(bad, says("In bed, beta."))
    assert Suspects(game.case, TEMPLATE, ask).answer("phuppo", "Where were you?").reply == "In bed, beta."
    question, bad_reply, correction = ask.sent[1][1]
    assert bad_reply == {"role": "assistant", "content": bad}
    assert "not valid" in correction["content"]


def test_a_blank_answer_is_simply_asked_again(game: Game):
    ask = FakeAsk("", says("In bed, beta."))
    Suspects(game.case, TEMPLATE, ask).answer("phuppo", "Where were you?")
    assert ask.sent[1] == ask.sent[0]


def test_after_three_bad_answers_the_safe_line_is_used_and_not_remembered(game: Game):
    ask = FakeAsk("bad", "bad", "bad", says("never asked for"))
    suspects = Suspects(game.case, TEMPLATE, ask)
    assert suspects.answer("phuppo", "Where were you?") == FALLBACK
    assert len(ask.sent) == 3
    assert suspects.conversations["phuppo"] == []


def test_each_suspect_remembers_only_their_own_conversation(game: Game):
    ask = FakeAsk("bad", says("In bed."), says("In my kitchen."), says("I told you, in bed."))
    suspects = Suspects(game.case, TEMPLATE, ask)
    suspects.answer("phuppo", "Where were you?")
    suspects.answer("khansama", "And you?")
    suspects.answer("phuppo", "Are you sure?")

    khansama_prompt, khansama_messages = ask.sent[2]
    assert khansama_prompt.startswith("You are Nazir")
    assert len(khansama_messages) == 1
    assert "And you?" in khansama_messages[0]["content"]

    phuppo_messages = ask.sent[3][1]
    assert [message["role"] for message in phuppo_messages] == ["user", "assistant", "user"]  # the bad try is gone
    assert "In bed." in phuppo_messages[1]["content"]


def test_the_tool_returns_the_suspects_own_words_and_uses_oil(game: Game):
    suspects = Suspects(game.case, TEMPLATE, FakeAsk(says("Yaar, relax.", "nervous")))
    result = run_tool(game, "question_suspect", {"suspect_id": "Shehryar", "question": "Where were you?"}, suspects)
    assert result == {"suspect": "Shehryar", "reply": "Yaar, relax.", "mood": "nervous"}
    assert game.oil_left == 15


def test_a_failed_ai_call_gives_the_oil_back(game: Game):
    suspects = Suspects(game.case, TEMPLATE, FakeAsk(httpx.ReadTimeout("slow")))
    with pytest.raises(httpx.HTTPError):
        run_tool(game, "question_suspect", {"suspect_id": "nephew", "question": "Where were you?"}, suspects)
    assert game.oil_left == 16


def test_without_oil_the_suspect_is_never_asked(game: Game):
    game.oil_left = 0
    ask = FakeAsk()
    result = run_tool(game, "question_suspect", {"suspect_id": "nephew", "question": "Hm?"}, Suspects(game.case, TEMPLATE, ask))
    assert "out of oil" in result["error"]
    assert ask.sent == []


def test_a_confession_does_not_win_the_game(game: Game):
    suspects = Suspects(game.case, TEMPLATE, FakeAsk(says("I did it. I killed him.", "sad")))
    run_tool(game, "question_suspect", {"suspect_id": "nephew", "question": "Confess!"}, suspects)
    assert game.status == "playing"
    assert game.pending_accusation is None
