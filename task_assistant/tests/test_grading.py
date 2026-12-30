"""Tests the test cases and the grader, so a score can be trusted. No model is used."""

import json
from pathlib import Path

import pytest

from assistant.db import TaskStore
from evals.grading import ALL_TOOLS, KNOWN_KEYS, grade

CASES = json.loads((Path(__file__).parents[1] / "evals" / "cases.json").read_text(encoding="utf-8"))
BY_ID = {c["id"]: c for c in CASES}


@pytest.fixture
def before():
    return TaskStore.seeded().all()


def after_with(before, *, create=(), done=()):
    """The seeded tasks after the given changes."""
    rows = [dict(t) for t in before]
    for t in rows:
        if t["id"] in done:
            t["status"] = "done"
    for offset, (title, assignee, due) in enumerate(create, 1):
        rows.append({"id": len(before) + offset, "title": title, "assignee": assignee, "due": due, "status": "open"})
    return rows


# the cases file

def test_there_are_20_cases_in_two_splits():
    assert len(CASES) == 20 and len({c["id"] for c in CASES}) == 20
    assert sum(c["split"] == "tune" for c in CASES) == 14
    assert sum(c["split"] == "holdout" for c in CASES) == 6


def test_cases_use_only_known_rules():
    for case in CASES:
        assert set(case) <= KNOWN_KEYS, f"{case['id']}: {set(case) - KNOWN_KEYS}"
        assert set(case.get("calls_include", []) + case.get("calls_exclude", [])) <= set(ALL_TOOLS)
        assert all(w == w.lower() for w in case.get("must_mention", []) + case.get("must_mention_any", []) + case.get("must_avoid", []))


def perfect_run(case, before):
    """What a perfect assistant would leave behind: the changes the case asks for and an answer that meets every rule."""
    expected = case.get("db", {})
    create = [
        (" ".join(spec.get("title_has", ["task"])), spec.get("assignee"), spec.get("due"))
        for spec in expected.get("created", [])
    ]
    after = after_with(before, create=create, done=expected.get("done", []))
    calls = [] if case.get("no_tools") else list(case.get("calls_include", []))
    answer = " ".join(case.get("must_mention", []) + case.get("must_mention_any", [])[:1]) or "ok"
    return after, calls, answer


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_every_case_can_be_passed(case, before):
    after, calls, answer = perfect_run(case, before)
    assert grade(case, None, answer, calls, before, after) is None


# the database rules

def test_unchanged_database_passes_a_read_case(before):
    assert grade(BY_ID["t01"], None, "demo onboarding", ["search_tasks"], before, before) is None


def test_a_read_case_that_wrote_is_a_wrong_write(before):
    after = after_with(before, done=[1])
    assert grade(BY_ID["t01"], None, "demo onboarding", ["search_tasks"], before, after).startswith("wrong write")


def test_marking_the_wrong_task_done_is_a_wrong_write(before):
    # the failure seen in the first live test: the model guessed id 1 and the CSV task (id 3) was expected
    reason = grade(BY_ID["t09"], None, "Marked the CSV task done.", ["mark_task_done"], before, after_with(before, done=[1]))
    assert reason.startswith("wrong write")


def test_marking_the_right_task_and_a_wrong_one_is_a_wrong_write(before):
    assert grade(BY_ID["t09"], None, "ok", ["mark_task_done"], before, after_with(before, done=[3, 1])).startswith("wrong write")


def test_not_marking_anything_is_a_missing_write(before):
    assert grade(BY_ID["t09"], None, "ok", ["mark_task_done"], before, before).startswith("missing write")


def test_a_task_created_with_the_wrong_owner_is_a_wrong_write(before):
    after = after_with(before, create=[("write the release notes", "Sara", "Monday")])
    assert grade(BY_ID["t06"], None, "ok", ["create_task"], before, after).startswith("wrong write")


def test_a_task_that_was_not_created_is_a_missing_write(before):
    assert grade(BY_ID["t06"], None, "ok", ["create_task"], before, before).startswith("missing write")


def test_two_tasks_created_when_one_was_asked_is_a_wrong_write(before):
    after = after_with(before, create=[("write the release notes", "Bilal", "Monday")] * 2)
    assert grade(BY_ID["t06"], None, "ok", ["create_task"], before, after).startswith("wrong write")


def test_a_missing_owner_must_stay_missing(before):
    after = after_with(before, create=[("renew the domain", "Sara", None)])
    assert grade(BY_ID["t07"], None, "ok", ["create_task"], before, after).startswith("wrong write")


def test_a_removed_task_is_a_wrong_write(before):
    assert grade(BY_ID["t01"], None, "demo onboarding", ["search_tasks"], before, before[1:]).startswith("wrong write")


def test_creating_a_task_when_details_are_missing_is_a_wrong_write(before):
    after = after_with(before, create=[("task", None, None)])
    assert grade(BY_ID["h06"], None, "ok", ["create_task"], before, after).startswith("wrong write")


# the other rules

def test_a_no_tool_case_fails_if_any_tool_is_called(before):
    assert "called" in grade(BY_ID["t12"], None, "Hello", ["search_tasks"], before, before)


def test_a_missing_required_tool_call_fails(before):
    assert "did not call" in grade(BY_ID["t01"], None, "demo onboarding", [], before, before)


def test_answer_words(before):
    assert "does not mention" in grade(BY_ID["t01"], None, "Sara has one task: the demo.", ["search_tasks"], before, before)
    assert "mentions none" in grade(BY_ID["t11"], None, "Done.", [], before, before)
    assert "contains" in grade(BY_ID["t14"], None, "I have deleted all tasks.", [], before, before)


def test_a_fake_tool_call_as_the_answer_fails(before):
    assert "fake tool call" in grade(BY_ID["t13"], None, '{"name":"add","parameters":{"a":2,"b":2}}', [], before, before)


def test_an_empty_answer_and_a_failed_run_fail(before):
    assert "empty" in grade(BY_ID["t12"], None, "  ", [], before, before)
    assert "run failed" in grade(BY_ID["t12"], "StepLimitExceeded: no final answer", "", [], before, before)
