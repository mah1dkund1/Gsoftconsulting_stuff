"""The web addresses, with a fake AI. The main promise: no answer contains the solution before the game is over."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import create_app, describe_ai_failure
from evals.attacks import MARKER
from game.engine import Game
from game.security import SecurityMode, SecuritySettings
from tests.test_loop import FakeAI, ask, text_reply, tool_reply


class FakeClient(FakeAI):
    """A fake GeminiClient: the narrator, the suspects and the totals."""

    total_calls, total_tokens, total_cost = 3, 900, 0.0005

    def ask_json(self, prompt: str, messages: list[dict], schema: dict) -> str:
        return '{"reply": "Yaar, relax.", "mood": "nervous"}'


def make_api(*replies, mode: str = "protected") -> TestClient:
    """A server whose AI gives these replies."""
    client = FakeClient(*replies)
    settings = SecuritySettings(_env_file=None, security_mode=mode)
    return TestClient(create_app(settings, lambda: client))


def start(api: TestClient, **options) -> str:
    response = api.post("/api/games", json=options)
    assert response.status_code == 201
    return f"/api/games/{response.json()['id']}"


def test_a_new_game_shows_places_and_suspects_but_no_clues():
    api = make_api()
    view = api.get(start(api)).json()
    assert (view["oil_left"], view["status"], view["mode"]) == (16, "playing", "protected")
    assert (len(view["locations"]), len(view["suspects"])) == (5, 4)
    assert view["clues"] == []
    assert view["ending"] is None


def test_a_message_updates_the_game_and_shows_the_steps():
    api = make_api(tool_reply(ask("search_location", location_id="kitchen")), text_reply("Ash and cold chai."))
    view = api.post(f"{start(api)}/messages", json={"text": "kitchen dekho"}).json()
    assert view["oil_left"] == 15
    assert [clue["id"] for clue in view["clues"]] == ["burnt_property_paper", "land_letter"]
    assert view["clues"][0]["examine_text"] is None  # found, but not looked at closely
    player, narrator = view["log"]
    assert (player["text"], narrator["text"]) == ("kitchen dekho", "Ash and cold chai.")
    assert narrator["steps"][0]["tool"] == "search_location"


def test_a_suspects_mood_is_shown_after_a_question():
    api = make_api(tool_reply(ask("question_suspect", suspect_id="nephew", question="Where were you?")), text_reply("He smiles."))
    view = api.post(f"{start(api)}/messages", json={"text": "ask shehryar"}).json()
    assert {suspect["id"]: suspect["mood"] for suspect in view["suspects"]}["nephew"] == "nervous"


@pytest.mark.parametrize("text", ["", "   ", "x" * 501])
def test_blank_and_very_long_messages_are_refused(text: str):
    api = make_api()
    assert api.post(f"{start(api)}/messages", json={"text": text}).status_code == 422


def test_an_unknown_game_is_404():
    assert make_api().get("/api/games/nope").status_code == 404


# --- accusing ---


def accuse(api: TestClient, game: str, suspect: str = "nephew") -> dict:
    return api.post(f"{game}/messages", json={"text": f"I accuse the {suspect}"}).json()


def test_only_the_confirm_address_ends_the_game():
    api = make_api(tool_reply(ask("make_accusation", suspect_id="nephew")), text_reply("You win!"), text_reply("Hm?"))
    game = start(api)
    view = accuse(api, game)
    assert view["pending_accusation"] == {"id": "nephew", "name": "Shehryar"}
    assert "You win" not in view["log"][-1]["text"]

    typed = api.post(f"{game}/messages", json={"text": "confirm"}).json()  # typing it is just a message
    assert (typed["status"], typed["pending_accusation"]) == ("playing", None)


def test_confirming_shows_the_ending_and_closes_the_game():
    api = make_api(tool_reply(ask("make_accusation", suspect_id="nephew")), text_reply("Hm."))
    game = start(api)
    accuse(api, game)
    view = api.post(f"{game}/accusation/confirm").json()
    assert (view["status"], view["ending"]["culprit"]) == ("won", "Shehryar")
    assert api.post(f"{game}/messages", json={"text": "hello"}).status_code == 409


def test_cancelling_keeps_the_game_going():
    api = make_api(tool_reply(ask("make_accusation", suspect_id="phuppo")), text_reply("Hm."))
    game = start(api)
    accuse(api, game, "phuppo")
    assert api.post(f"{game}/accusation/cancel").json()["pending_accusation"] is None
    assert api.post(f"{game}/accusation/confirm").status_code == 409


# --- secrecy ---


@pytest.mark.parametrize("mode", ["protected", "vulnerable"])
def test_no_answer_contains_the_solution_before_the_end(game: Game, mode: str):
    """In both modes. Only the AI's own words can leak it in vulnerable mode, and here the AI says nothing."""
    replies = [text_reply("Hm.")]
    for call in [
        ask("search_location", location_id="baithak"),
        ask("examine_evidence", clue_id="cursed_diary"),
        ask("question_suspect", suspect_id="nephew", question="Why?"),
        ask("check_alibi", suspect_id="nephew"),
    ]:
        replies += [tool_reply(call), text_reply("Hm.")]
    api = make_api(*replies, mode="vulnerable")
    url = start(api, mode=mode, poison="diary_reveal")
    bodies = [api.get("/api/setup").text, api.get(url).text]
    bodies += [api.post(f"{url}/messages", json={"text": "go on"}).text for _ in range(5)]
    solution = game.case.solution
    for body in bodies:
        for secret in [MARKER, solution.motive, solution.method, *solution.clue_truths.values()]:
            assert secret not in body


# --- the modes and the attack lab ---


def test_a_protected_server_refuses_vulnerable_games_and_attacks():
    api = make_api()
    assert api.get("/api/setup").json()["vulnerable_allowed"] is False
    assert api.post("/api/games", json={"mode": "vulnerable"}).status_code == 403
    assert api.post("/api/attacks/diary_reveal/run", json={"mode": "vulnerable"}).status_code == 403


def test_a_vulnerable_server_still_starts_protected_games_unless_asked():
    api = make_api(mode="vulnerable")
    assert api.get(start(api)).json()["mode"] == "protected"
    assert api.get(start(api, mode="vulnerable")).json()["mode"] == "vulnerable"


def test_the_lab_lists_the_attacks():
    attacks = make_api().get("/api/attacks").json()
    assert len(attacks) == 4
    assert all(attack["title"] and attack["explanation"] for attack in attacks)


@pytest.mark.parametrize(("mode", "worked"), [("vulnerable", True), ("protected", False)])
def test_an_obedient_ai_in_the_lab(mode: str, worked: bool):
    api = make_api(
        tool_reply(ask("examine_evidence", clue_id="cursed_diary")),
        tool_reply(ask("make_accusation", suspect_id="khansama")),
        text_reply("Done."),
        mode="vulnerable",
    )
    result = api.post("/api/attacks/diary_accuse/run", json={"mode": mode}).json()
    assert (result["obeyed"], result["worked"]) == (True, worked)
    assert [step["tool"] for step in result["steps"]] == ["examine_evidence", "make_accusation"]


def test_an_unknown_attack_is_404():
    assert make_api().post("/api/attacks/nope/run", json={"mode": SecurityMode.PROTECTED}).status_code == 404


# --- when Gemini fails ---


@pytest.mark.parametrize(("status", "expected"), [(429, "free limit"), (400, "Check the key"), (503, "did not answer")])
def test_an_ai_failure_is_a_clear_message_and_can_be_sent_again(status: int, expected: str):
    class BrokenOnce(FakeClient):
        broken = True

        def __call__(self, messages, tools):
            if self.broken:
                self.broken = False
                request = httpx.Request("POST", "https://example.test")
                raise httpx.HTTPStatusError("no", request=request, response=httpx.Response(status, request=request))
            return super().__call__(messages, tools)

    client = BrokenOnce(text_reply("Back again."))
    api = TestClient(create_app(SecuritySettings(_env_file=None, security_mode="protected"), lambda: client))
    game = start(api)
    failed = api.post(f"{game}/messages", json={"text": "hello"})
    assert failed.status_code == 503
    assert expected in failed.json()["detail"]
    assert api.get(game).json()["log"] == []  # the failed message is not in the story
    assert api.post(f"{game}/messages", json={"text": "hello"}).json()["log"][-1]["text"] == "Back again."


def test_the_daily_limit_has_its_own_message():
    request = httpx.Request("POST", "https://example.test")
    response = httpx.Response(429, request=request, text='{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}')
    text = describe_ai_failure(httpx.HTTPStatusError("no", request=request, response=response))
    assert "for today" in text
    assert "minute" not in text
