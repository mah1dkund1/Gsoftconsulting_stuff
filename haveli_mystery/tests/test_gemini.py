"""The translation to and from Gemini, with a fake server. No key and no internet needed."""

import json
import logging

import httpx
import pytest

from game.engine import Game
from game.gemini import GeminiClient, GeminiSettings
from game.loop import MAX_STEPS, STEP_LIMIT_REPLY, run_turn


def call_part(call_id: str, place: str, **extra) -> dict:
    return {"functionCall": {"name": "search_location", "id": call_id, "args": {"location_id": place}}, **extra}


def make_client(*replies: dict | httpx.Response | Exception) -> tuple[GeminiClient, list[httpx.Request]]:
    """A client whose server answers with these replies, and the list of requests it received.

    A reply is the JSON of a normal answer, a whole response such as a 503, or an error to raise.
    """
    waiting, requests = list(replies), []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        reply = waiting.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, httpx.Response) else httpx.Response(200, json=reply)

    settings = GeminiSettings(_env_file=None, gemini_api_key="test-key", gemini_model="test-model")
    client = GeminiClient(settings, httpx.Client(transport=httpx.MockTransport(handle)), sleep=lambda seconds: None)
    return client, requests


def model_says(*parts: dict) -> dict:
    return {"candidates": [{"content": {"role": "model", "parts": list(parts)}}]}


def test_a_search_goes_through_the_loop(game: Game):
    signed = call_part("a1", "kitchen", thoughtSignature="sig")
    client, requests = make_client(model_says(signed), model_says({"text": "You find ash."}))
    assert run_turn(game, "kitchen dekho", "the prompt", client) == "You find ash."
    assert game.searched == {"kitchen"}

    user, model, result = json.loads(requests[1].content)["contents"]
    assert "kitchen dekho" in user["parts"][0]["text"]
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
    assert body["systemInstruction"]["parts"][0]["text"].startswith("the prompt")
    assert [content["role"] for content in body["contents"]] == ["user"]
    assert requests[0].headers["x-goog-api-key"] == "test-key"
    assert "test-key" not in str(requests[0].url)


@pytest.mark.parametrize("data", [{}, {"candidates": []}, {"candidates": [{"finishReason": "SAFETY"}]}])
def test_blocked_or_empty_replies_end_at_the_step_limit(game: Game, data: dict):
    client, requests = make_client(*[data] * MAX_STEPS)
    assert run_turn(game, "hello", "the prompt", client) == STEP_LIMIT_REPLY
    assert len(requests) == MAX_STEPS


def test_a_suspect_question_asks_for_json_and_includes_the_conversation():
    client, requests = make_client(model_says({"text": '{"reply": "Hm.", "mood": "calm"}'}))
    messages = [
        {"role": "user", "content": "Where were you?"},
        {"role": "assistant", "content": "In bed."},
        {"role": "user", "content": "Sure?"},
    ]
    assert client.ask_json("You are Naseem.", messages, {"type": "object"}) == '{"reply": "Hm.", "mood": "calm"}'
    body = json.loads(requests[0].content)
    assert "tools" not in body
    assert body["generationConfig"]["responseJsonSchema"] == {"type": "object"}
    assert [content["role"] for content in body["contents"]] == ["user", "model", "user"]


# --- retries ---

HELLO = model_says({"text": "Hello."})


@pytest.mark.parametrize("failure", [httpx.Response(503), httpx.Response(429), httpx.ReadTimeout("slow")])
def test_a_temporary_failure_is_tried_again(game: Game, failure):
    client, requests = make_client(failure, HELLO)
    assert run_turn(game, "hello", "the prompt", client) == "Hello."
    assert len(requests) == 2


def test_waits_get_longer_and_then_it_gives_up(game: Game):
    client, requests = make_client(*[httpx.Response(503) for _ in range(4)])
    waits = []
    client.sleep = waits.append
    with pytest.raises(httpx.HTTPStatusError):
        run_turn(game, "hello", "the prompt", client)
    assert waits == [1, 2]
    assert len(requests) == 3


def test_a_wrong_key_or_bad_request_is_not_tried_again(game: Game):
    client, requests = make_client(httpx.Response(400))
    with pytest.raises(httpx.HTTPStatusError):
        run_turn(game, "hello", "the prompt", client)
    assert len(requests) == 1


def test_the_servers_own_waiting_time_is_used(game: Game):
    client, _ = make_client(httpx.Response(429, headers={"retry-after": "7"}), HELLO)
    waits = []
    client.sleep = waits.append
    run_turn(game, "hello", "the prompt", client)
    assert waits == [7]


def test_the_daily_limit_is_not_tried_again(game: Game):
    client, requests = make_client(httpx.Response(429, text='{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}'))
    with pytest.raises(httpx.HTTPStatusError):
        run_turn(game, "hello", "the prompt", client)
    assert len(requests) == 1


def test_a_very_long_wait_gives_up_at_once(game: Game):
    client, requests = make_client(httpx.Response(429, headers={"retry-after": "3600"}))
    with pytest.raises(httpx.HTTPStatusError):
        run_turn(game, "hello", "the prompt", client)
    assert len(requests) == 1


# --- logging and cost ---


def test_every_try_is_logged_and_the_key_never_is(game: Game, caplog):
    usage = {"promptTokenCount": 1000, "candidatesTokenCount": 60, "thoughtsTokenCount": 40}
    client, _ = make_client(httpx.Response(503), {**HELLO, "usageMetadata": usage})
    with caplog.at_level(logging.INFO, logger="game"):
        run_turn(game, "hello", "the prompt", client)
    failed, worked = [record.data for record in caplog.records if record.message == "llm_call"]
    assert (failed["outcome"], failed["retry"]) == ("HTTP 503", 0)
    assert (worked["outcome"], worked["retry"]) == ("ok", 1)
    assert (worked["input_tokens"], worked["output_tokens"]) == (1000, 100)
    assert worked["cost_usd"] == pytest.approx(0.00055)  # 1000 x $0.30 + 100 x $2.50, per million
    assert "test-key" not in str([failed, worked])


def test_totals_add_up_over_the_game(game: Game):
    answer = {**HELLO, "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 100}}
    client, _ = make_client(answer, answer)
    run_turn(game, "hello", "the prompt", client)
    run_turn(game, "hello", "the prompt", client)
    assert (client.total_calls, client.total_tokens) == (2, 2200)
    assert client.total_cost == pytest.approx(0.0011)
