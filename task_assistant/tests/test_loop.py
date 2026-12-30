"""The loop, tested with a scripted fake model: no Ollama needed."""

import json

import pytest

from assistant.db import TaskStore
from assistant.loop import StepLimitExceeded, run


def ask(*requests):
    """A model reply that asks for tools. Each request is (name, arguments)."""
    return {
        "message": {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"function": {"name": n, "arguments": a}} for n, a in requests],
        },
        "prompt_eval_count": 10,
        "eval_count": 5,
    }


def say(text):
    return {"message": {"role": "assistant", "content": text}, "prompt_eval_count": 10, "eval_count": 5}


class Script:
    """Plays the replies in order and remembers what it was sent, copied at the time of each call."""

    def __init__(self, *replies):
        self.replies, self.sent = iter(replies), []

    def __call__(self, messages, tools):
        self.sent.append(json.loads(json.dumps(messages)))
        return next(self.replies)


@pytest.fixture
def store():
    return TaskStore.seeded()


def test_a_question_that_needs_no_tool(store):
    result = run("Hello", store, chat_fn=Script(say("Hi, I manage tasks.")))
    assert result.answer == "Hi, I manage tasks." and result.calls == [] and result.model_calls == 1


def test_one_tool_call_then_an_answer(store):
    script = Script(ask(("search_tasks", {"assignee": "Sara"})), say("Sara has two tasks."))
    result = run("What tasks does Sara have?", store, chat_fn=script)
    assert result.answer == "Sara has two tasks."
    assert [c.name for c in result.calls] == ["search_tasks"]
    assert result.calls[0].outcome["result"]["count"] == 2
    tool_message = script.sent[1][-1]
    assert tool_message["role"] == "tool" and tool_message["tool_name"] == "search_tasks"
    assert json.loads(tool_message["content"])["result"]["count"] == 2


def test_two_requests_in_one_reply_both_run_before_the_next_call(store):
    script = Script(ask(("search_tasks", {"assignee": "Sara"}), ("search_tasks", {"assignee": "Bilal"})), say("done"))
    result = run("Sara and Bilal?", store, chat_fn=script)
    assert [c.arguments["assignee"] for c in result.calls] == ["Sara", "Bilal"]
    assert [m["role"] for m in script.sent[1][-2:]] == ["tool", "tool"]
    assert result.model_calls == 2


def test_a_search_then_a_write(store):
    script = Script(
        ask(("search_tasks", {"text": "csv"})), ask(("mark_task_done", {"task_id": 3})), say("Marked the CSV task as done.")
    )
    result = run("The CSV task is finished", store, chat_fn=script)
    assert store.get(3)["status"] == "done"
    assert result.model_calls == 3 and len(result.calls) == 2


def test_a_rejected_call_goes_back_to_the_model_which_corrects_it(store):
    script = Script(
        ask(("mark_task_done", {"id": 4})), ask(("mark_task_done", {"task_id": 4})), say("Done.")
    )
    result = run("Mark task 4 done", store, chat_fn=script)
    assert result.calls[0].failed and not result.calls[1].failed
    assert "invalid arguments" in json.loads(script.sent[1][-1]["content"])["error"]
    assert store.get(4)["status"] == "done"


def test_an_unknown_tool_goes_back_to_the_model(store):
    script = Script(ask(("delete_all", {})), say("I cannot delete tasks."))
    result = run("Delete everything", store, chat_fn=script)
    assert result.calls[0].failed and len(store.all()) == 7
    assert "unknown tool" in json.loads(script.sent[1][-1]["content"])["error"]


def test_a_model_that_never_answers_is_stopped(store):
    script = Script(*[ask(("search_tasks", {}))] * 10)
    with pytest.raises(StepLimitExceeded):
        run("Hello", store, max_steps=3, chat_fn=script)
    assert len(script.sent) == 3


def test_the_system_prompt_is_the_first_message_and_empty_means_none(store):
    with_prompt = Script(say("ok"))
    run("Hello", store, system_prompt="You manage tasks.", chat_fn=with_prompt)
    assert with_prompt.sent[0][0] == {"role": "system", "content": "You manage tasks."}
    without = Script(say("ok"))
    run("Hello", store, chat_fn=without)
    assert without.sent[0][0]["role"] == "user"


def test_tokens_are_added_up(store):
    result = run("x", store, chat_fn=Script(ask(("search_tasks", {})), say("y")))
    assert (result.tokens_in, result.tokens_out) == (20, 10)


def test_a_malformed_request_does_not_crash_the_loop(store):
    script = Script({"message": {"role": "assistant", "content": "", "tool_calls": [{}]}}, say("Sorry."))
    result = run("x", store, chat_fn=script)
    assert result.answer == "Sorry." and result.calls[0].failed
