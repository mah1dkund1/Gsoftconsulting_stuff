import json

import pytest

from assistant import tools as tools_module
from assistant.db import TaskStore
from assistant.tools import build_tools, execute_tool


@pytest.fixture
def store():
    return TaskStore.seeded()


@pytest.fixture
def tools(store):
    return build_tools(store)


# the schema the model is shown

def test_there_are_three_tools(tools):
    assert set(tools) == {"search_tasks", "create_task", "mark_task_done"}


def test_schema_is_short_and_has_no_noise(tools):
    for tool in tools.values():
        parameters = tool.schema()["function"]["parameters"]
        assert parameters["type"] == "object"
        for spec in parameters["properties"].values():
            assert "anyOf" not in spec and "default" not in spec and "title" not in spec
            assert "type" in spec and "description" in spec


def test_only_the_needed_fields_are_required(tools):
    required = {name: set(t.schema()["function"]["parameters"]["required"]) for name, t in tools.items()}
    assert required == {"search_tasks": set(), "create_task": {"title"}, "mark_task_done": {"task_id"}}


# search

def test_search_by_person(tools):
    outcome = execute_tool(tools, "search_tasks", {"assignee": "Sara"})
    assert outcome["result"]["count"] == 2
    assert {t["id"] for t in outcome["result"]["tasks"]} == {4, 5}


def test_search_with_no_filters_lists_everything(tools):
    assert execute_tool(tools, "search_tasks", {})["result"]["count"] == 7


def test_search_by_status_and_text(tools):
    assert execute_tool(tools, "search_tasks", {"status": "done"})["result"]["count"] == 1
    assert execute_tool(tools, "search_tasks", {"text": "csv"})["result"]["tasks"][0]["id"] == 3


def test_search_with_no_match_is_a_result_not_an_error(tools):
    assert execute_tool(tools, "search_tasks", {"assignee": "Priya"}) == {"result": {"tasks": [], "count": 0}}


@pytest.mark.parametrize("empty", ["null", "NULL", "none", "", "  "])
def test_a_filter_written_as_null_text_means_not_given(tools, empty):
    outcome = execute_tool(tools, "search_tasks", {"assignee": "Sara", "status": empty, "text": empty})
    assert outcome["result"]["count"] == 2


def test_search_rejects_a_status_that_does_not_exist(tools):
    outcome = execute_tool(tools, "search_tasks", {"status": "finished"})
    assert "invalid arguments" in outcome["error"] and "status" in outcome["error"]


# create

def test_create_adds_a_task(tools, store):
    outcome = execute_tool(tools, "create_task", {"title": "Write the release notes", "assignee": "Bilal", "due": "Monday"})
    assert outcome["result"]["created"]["id"] == 8
    assert store.get(8)["assignee"] == "Bilal"


def test_create_needs_a_title(tools, store):
    outcome = execute_tool(tools, "create_task", {"assignee": "Sara"})
    assert "title: Field required" in outcome["error"]
    assert len(store.all()) == 7


@pytest.mark.parametrize("title", ["", "   ", "null", None])
def test_create_refuses_an_empty_title(tools, store, title):
    outcome = execute_tool(tools, "create_task", {"title": title})
    assert "invalid arguments" in outcome["error"]
    assert len(store.all()) == 7


def test_create_refuses_a_very_long_title(tools, store):
    assert "invalid arguments" in execute_tool(tools, "create_task", {"title": "x" * 201})["error"]
    assert len(store.all()) == 7


def test_create_trims_spaces_and_reads_null_text_as_missing(tools):
    task = execute_tool(tools, "create_task", {"title": "  Renew the domain ", "assignee": "null", "due": ""})["result"]["created"]
    assert task["title"] == "Renew the domain" and task["assignee"] is None and task["due"] is None


# mark done

def test_mark_done(tools, store):
    assert execute_tool(tools, "mark_task_done", {"task_id": 4})["result"]["done"]["status"] == "done"
    assert store.get(4)["status"] == "done"


def test_an_id_written_as_text_is_accepted(tools):
    assert "result" in execute_tool(tools, "mark_task_done", {"task_id": "4"})


@pytest.mark.parametrize("task_id", [0, -1, "four", None, 1.5])
def test_mark_done_rejects_a_bad_id(tools, store, task_id):
    outcome = execute_tool(tools, "mark_task_done", {"task_id": task_id})
    assert "invalid arguments" in outcome["error"]
    assert all(t["status"] == "open" for t in store.search(status="open"))


def test_mark_done_unknown_id_says_so(tools):
    assert execute_tool(tools, "mark_task_done", {"task_id": 99}) == {"error": "there is no task with id 99"}


def test_mark_done_twice_says_so(tools):
    assert execute_tool(tools, "mark_task_done", {"task_id": 7}) == {"error": "task 7 is already done"}


# the gate

def test_unknown_tool_names_the_real_ones(tools):
    outcome = execute_tool(tools, "delete_all_tasks", {})
    assert "unknown tool" in outcome["error"] and "search_tasks" in outcome["error"]


def test_extra_keys_are_rejected(tools):
    assert "invalid arguments" in execute_tool(tools, "search_tasks", {"assignee": "Sara", "limit": 3})["error"]


@pytest.mark.parametrize("arguments", ["Sara", ["Sara"], 5, None])
def test_arguments_that_are_not_an_object_are_rejected(tools, arguments):
    assert "invalid arguments" in execute_tool(tools, "search_tasks", arguments)["error"]


def test_an_unexpected_failure_is_logged_and_not_shown_to_the_model(tools, store, caplog):
    def broken(**kwargs):
        raise RuntimeError("secret path /srv/db/passwords")

    store.search = broken
    with caplog.at_level("ERROR", logger="assistant.tools"):
        outcome = execute_tool(tools, "search_tasks", {})
    assert outcome == {"error": "the tool failed unexpectedly"}
    assert "secret path" not in json.dumps(outcome)
    assert "secret path" in caplog.text


def test_execute_tool_never_raises(tools):
    assert tools_module.execute_tool(tools, "", None)
