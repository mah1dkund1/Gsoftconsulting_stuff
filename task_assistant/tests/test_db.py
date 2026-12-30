import sqlite3

import pytest

from assistant.db import AlreadyDone, TaskNotFound, TaskStore


@pytest.fixture
def store():
    return TaskStore.seeded()


def test_seeded_store_has_the_example_tasks(store):
    tasks = store.all()
    assert len(tasks) == 7
    assert [t["id"] for t in tasks] == [1, 2, 3, 4, 5, 6, 7]


def test_seeding_twice_does_not_duplicate(tmp_path):
    path = str(tmp_path / "tasks.db")
    TaskStore.seeded(path)
    assert len(TaskStore.seeded(path).all()) == 7


def test_create_returns_the_new_task_with_an_id(store):
    task = store.create("Write the release notes", "Bilal", "Monday")
    assert task == {"id": 8, "title": "Write the release notes", "assignee": "Bilal", "due": "Monday", "status": "open"}
    assert store.get(8) == task


def test_create_without_assignee_or_due(store):
    task = store.create("Renew the domain")
    assert task["assignee"] is None and task["due"] is None


def test_blank_title_is_refused_by_the_database(store):
    with pytest.raises(sqlite3.IntegrityError):
        store.create("   ")


def test_search_by_assignee_ignores_case(store):
    assert [t["id"] for t in store.search(assignee="sara")] == [4, 5]


def test_search_by_status(store):
    assert [t["id"] for t in store.search(status="done")] == [7]
    assert len(store.search(status="open")) == 6


def test_search_by_text_ignores_case(store):
    assert [t["id"] for t in store.search(text="CSV")] == [3]


def test_search_filters_combine(store):
    assert [t["id"] for t in store.search(assignee="Ahmar", status="open")] == [2]
    assert store.search(assignee="Ahmar", status="open", text="login") == []


def test_search_with_no_filters_returns_everything(store):
    assert len(store.search()) == 7


def test_search_for_nobody_returns_an_empty_list(store):
    assert store.search(assignee="Priya") == []


def test_percent_and_underscore_in_text_are_not_wildcards(store):
    assert store.search(text="%") == []
    assert store.search(text="_") == []


def test_text_that_looks_like_sql_is_only_text(store):
    assert store.search(assignee="x' OR '1'='1") == []
    assert store.search(text="'; DROP TABLE tasks; --") == []
    assert len(store.all()) == 7


def test_a_title_that_looks_like_sql_is_stored_as_text(store):
    task = store.create("x'); DROP TABLE tasks; --")
    assert store.get(task["id"])["title"] == "x'); DROP TABLE tasks; --"
    assert len(store.all()) == 8


def test_mark_done(store):
    assert store.mark_done(4)["status"] == "done"
    assert store.get(4)["status"] == "done"


def test_mark_done_changes_only_that_task(store):
    before = {t["id"]: t for t in store.all()}
    store.mark_done(4)
    after = {t["id"]: t for t in store.all()}
    assert {i for i in before if before[i] != after[i]} == {4}


def test_mark_done_twice_is_an_error(store):
    with pytest.raises(AlreadyDone):
        store.mark_done(7)


def test_unknown_task_is_an_error(store):
    with pytest.raises(TaskNotFound, match="99"):
        store.mark_done(99)
    with pytest.raises(TaskNotFound):
        store.get(0)
