"""The task database: one SQLite table, and the only code that writes SQL.

Every query uses placeholders, never string formatting, so a value the model sends cannot change the query.
"""

import sqlite3
from datetime import UTC, datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL CHECK (length(trim(title)) > 0),
    assignee   TEXT,
    due        TEXT,
    status     TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done')),
    created_at TEXT NOT NULL
)
"""

# (title, assignee, due, status): the same people and tasks as the labs, plus one nobody owns and one already done
SEED_TASKS = [
    ("Profile the checkout API calls", "Bilal", "Friday", "open"),
    ("Compress the product images", "Ahmar", "next release", "open"),
    ("Draft the CSV export requirements", "Hina", "March 12", "open"),
    ("Book the client demo", "Sara", "March 24", "open"),
    ("Update the onboarding docs", "Sara", None, "open"),
    ("Renew the SSL certificate", None, "March 20", "open"),
    ("Fix the login bug", "Ahmar", "Friday", "done"),
]


class TaskError(Exception):
    """A problem the model can fix or report. The message is safe to show it."""


class TaskNotFound(TaskError):
    pass


class AlreadyDone(TaskError):
    pass


def _task(row: sqlite3.Row) -> dict:
    return {key: row[key] for key in ("id", "title", "assignee", "due", "status")}


class TaskStore:
    def __init__(self, path: str = ":memory:"):
        self._db = sqlite3.connect(path)
        self._db.row_factory = sqlite3.Row
        self._db.execute(SCHEMA)
        self._db.commit()

    @classmethod
    def seeded(cls, path: str = ":memory:") -> "TaskStore":
        """A store with the example tasks. A store that already has tasks is left as it is."""
        store = cls(path)
        if not store.all():
            for title, assignee, due, status in SEED_TASKS:
                store._db.execute(
                    "INSERT INTO tasks (title, assignee, due, status, created_at) VALUES (?, ?, ?, ?, ?)",
                    (title, assignee, due, status, _now()),
                )
            store._db.commit()
        return store

    def create(self, title: str, assignee: str | None = None, due: str | None = None) -> dict:
        cursor = self._db.execute(
            "INSERT INTO tasks (title, assignee, due, created_at) VALUES (?, ?, ?, ?)",
            (title, assignee, due, _now()),
        )
        self._db.commit()
        return self.get(cursor.lastrowid)

    def get(self, task_id: int) -> dict:
        row = self._db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise TaskNotFound(f"there is no task with id {task_id}")
        return _task(row)

    def search(self, assignee: str | None = None, status: str | None = None, text: str | None = None) -> list[dict]:
        """Tasks matching every filter that is given. No filters returns every task."""
        conditions, values = [], []
        if assignee is not None:
            conditions.append("lower(assignee) = lower(?)")
            values.append(assignee)
        if status is not None:
            conditions.append("status = ?")
            values.append(status)
        if text is not None:
            # % and _ in the text are literal characters, not wildcards
            escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            conditions.append("lower(title) LIKE lower(?) ESCAPE '\\'")
            values.append(f"%{escaped}%")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        rows = self._db.execute(f"SELECT * FROM tasks{where} ORDER BY id", values).fetchall()  # noqa: S608
        return [_task(row) for row in rows]

    def mark_done(self, task_id: int) -> dict:
        task = self.get(task_id)
        if task["status"] == "done":
            raise AlreadyDone(f"task {task_id} is already done")
        self._db.execute("UPDATE tasks SET status = 'done' WHERE id = ?", (task_id,))
        self._db.commit()
        return self.get(task_id)

    def all(self) -> list[dict]:
        return self.search()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
