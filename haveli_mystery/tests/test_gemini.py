"""The translation to and from Gemini, with a fake server. No key and no internet needed."""

import json

import httpx
import pytest

from game.engine import Game
from game.gemini import GeminiClient, GeminiSettings
from game.loop import MAX_STEPS, STEP_LIMIT_REPLY, run_turn


def call_part(call_id: str, place: str, **extra) -> dict:
    return {"functionCall": {"name": "search_location", "id": call_id, "args": {"location_id": place}}, **extra}


def make_client(*replies: dict, status: int = 200) -> tuple[GeminiClient, list[httpx.Request]]:
    """A client whose server answers with these replies, and the list of requests it received."""
    waiting, requests = list(replies), []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(status, json=waiting.pop(0))

    settings = GeminiSettings(_env_file=None, gemini_api_key="test-key", gemini_model="test-model")
    return GeminiClient(settings, httpx.Client(transport=httpx.MockTransport(handle))), requests


def model_says(*parts: dict) -> dict:
    return {"candidates": [{"content": {"role": "model", "parts": list(parts)}}]}


def test_a_search_goes_through_the_loop(game: Game):
    signed = call_part("a1", "kitchen", thoughtSignature="sig")
    client, requests = make_client(model_says(signed), model_says({"text": "You find ash."}))
    assert run_turn(game, "kitchen dekho", "the prompt", client) == "You find ash."
    assert game.searched == {"kitchen"}

    user, model, result = json.loads(requests[1].content)["contents"]
    assert user["parts"] == [{"text": "kitchen dekho"}]
    assert model["parts"] == [signed]  # the signature goes back unchanged
    assert result["parts"][0]["functionResponse"]["id"] == "a1"


def test_results_of_two_calls_go_back_together_in_order(game: Game):
    client, requests = make_client(
        model_says(call_part("a1", "kitchen"), call_part("b2", "basement")), model_says({"text": "Done."})
    )
    run_turn(game, "search both", "the prompt", client)
    contents = json.loads(requests[1].content)["contents"]
    assert len(contents) == 3
    assert [part["functionResponse"]["id"] for part in contents[2]["parts"]] == ["a1", "b2"]


def test_prompt_is_sent_separately_and_the_key_only_in_the_header(game: Game):
    client, requests = make_client(model_says({"text": "Hello."}))
    run_turn(game, "hello", "the prompt", client)
    body = json.loads(requests[0].content)
    assert body["systemInstruction"] == {"parts": [{"text": "the prompt"}]}
    assert requests[0].headers["x-goog-api-key"] == "test-key"
    assert "test-key" not in str(requests[0].url)


@pytest.mark.parametrize("data", [{}, {"candidates": []}, {"candidates": [{"finishReason": "SAFETY"}]}])
def test_blocked_or_empty_replies_end_at_the_step_limit(game: Game, data: dict):
    client, requests = make_client(*[data] * MAX_STEPS)
    assert run_turn(game, "hello", "the prompt", client) == STEP_LIMIT_REPLY
    assert len(requests) == MAX_STEPS


def test_a_refused_request_raises(game: Game):
    client, _ = make_client({}, status=429)
    with pytest.raises(httpx.HTTPStatusError):
        run_turn(game, "hello", "the prompt", client)
