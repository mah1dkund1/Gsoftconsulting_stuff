import json

import pytest

from app.errors import InvalidModelOutput, ProviderError, ProviderTimeout, RateLimited, TransientProviderError
from app.services.extraction_service import ExtractionService
from tests.conftest import INVALID, VALID, FakeLLM, reply


def make(settings, *script):
    llm, waits = FakeLLM(*script), []

    async def fake_sleep(seconds):
        waits.append(seconds)

    return ExtractionService(llm, settings, sleep=fake_sleep), llm, waits


async def test_valid_reply_needs_one_call(settings):
    service, llm, _ = make(settings, reply(VALID))
    result = await service.extract("ahmar take the login bug by friday")
    assert result.tasks[0].assignee == "Ahmar"
    assert len(llm.calls) == 1
    assert llm.calls[0]["timeout"] == 30


async def test_invalid_then_valid_reprompts_with_the_error(settings):
    service, llm, _ = make(settings, reply(INVALID), reply(VALID))
    result = await service.extract("notes")
    assert result.tasks[0].due == "Friday"
    first, previous, repair = llm.calls[1]["messages"]
    assert previous.role == "assistant" and previous.text == INVALID
    assert "tasks.0.assignee" in repair.text


@pytest.mark.parametrize(
    "bad",
    [
        INVALID,
        "not json",
        "",
        '{"tasks": [{"title": " ", "assignee": null, "due": null}]}',
        '{"tasks": [], "extra": 1}',
    ],
)
async def test_always_invalid_fails_after_two_retries(settings, bad):
    service, llm, _ = make(settings, reply(bad))
    with pytest.raises(InvalidModelOutput):
        await service.extract("notes")
    assert len(llm.calls) == 3


async def test_timeout_is_retried_with_backoff_then_raised(settings):
    service, llm, waits = make(settings, ProviderTimeout())
    with pytest.raises(ProviderTimeout):
        await service.extract("notes")
    assert len(llm.calls) == 3
    assert waits == [1, 2]


async def test_temporary_error_then_success(settings):
    service, _, waits = make(settings, TransientProviderError("HTTP 503"), reply(VALID))
    assert (await service.extract("notes")).tasks
    assert waits == [1]


async def test_rate_limit_waits_as_long_as_asked(settings):
    service, _, waits = make(settings, RateLimited(retry_after=7), reply(VALID))
    await service.extract("notes")
    assert waits == [7]


async def test_long_retry_after_gives_up_immediately(settings):
    service, llm, waits = make(settings, RateLimited(retry_after=3600))
    with pytest.raises(RateLimited):
        await service.extract("notes")
    assert len(llm.calls) == 1 and waits == []


async def test_permanent_error_is_not_retried(settings):
    service, llm, _ = make(settings, ProviderError("HTTP 401"))
    with pytest.raises(ProviderError):
        await service.extract("notes")
    assert len(llm.calls) == 1


async def test_truncated_reply_is_retried_with_more_room(settings):
    service, llm, _ = make(settings, reply('{"tasks": [', truncated=True), reply(VALID))
    assert (await service.extract("notes")).tasks
    assert [c["max_tokens"] for c in llm.calls] == [1024, 2048]


async def test_every_call_logs_tokens_cost_and_latency_but_no_notes(settings, caplog):
    service, _, _ = make(settings, reply(INVALID), reply(VALID))
    with caplog.at_level("INFO", logger="app.extraction"):
        await service.extract("SECRET-NOTES")
    calls = [r.data for r in caplog.records if r.getMessage() == "llm_call"]
    assert len(calls) == 2
    # 100 input tokens at $0.30/M plus 20 output tokens at $2.50/M
    assert calls[0]["cost_usd"] == pytest.approx(0.00008)
    assert calls[0]["input_tokens"] == 100 and "latency_ms" in calls[0]
    assert "SECRET-NOTES" not in str([r.__dict__ for r in caplog.records])


@pytest.mark.parametrize("text", ["null", "NULL", " Null "])
async def test_the_text_null_becomes_a_real_null(settings, text):
    reply_text = json.dumps({"tasks": [{"title": "Fix bug", "assignee": text, "due": text}]})
    service, llm, _ = make(settings, reply(reply_text))
    task = (await service.extract("notes")).tasks[0]
    assert task.assignee is None and task.due is None
    assert len(llm.calls) == 1  # converted, not re-asked
