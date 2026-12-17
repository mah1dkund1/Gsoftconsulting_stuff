"""Populate the running API with realistic demo data.

Goes through the real HTTP API (not SQL), so audit-log history, versions and
membership rules are produced exactly as they would be in normal use.

    uvicorn app.main:app                  # terminal 1
    python scripts/seed_demo_data.py      # terminal 2

Refuses to run on a non-empty database. To start over:
    alembic downgrade base ; alembic upgrade head
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
client = httpx.Client(base_url=f"{API_URL}/api/v1", timeout=15)


def call(method: str, path: str, expect: int, actor: int | None = None, **kw: Any) -> Any:
    headers = {"X-Actor-Id": str(actor)} if actor else {}
    r = client.request(method, path, headers=headers, **kw)
    if r.status_code != expect:
        sys.exit(f"{method} {path} -> {r.status_code} (wanted {expect}): {r.text}")
    return r.json() if r.content else None


def due(days: int) -> str:
    """Due date `days` from now (negative = overdue), end of that day, UTC."""
    d = datetime.now(timezone.utc) + timedelta(days=days)
    return d.replace(hour=17, minute=0, second=0, microsecond=0).isoformat()


USERS = [
    ("Alice Johnson", "alice.johnson@acme-demo.com"),
    ("Bilal Khan", "bilal.khan@acme-demo.com"),
    ("Carla Mendes", "carla.mendes@acme-demo.com"),
    ("Dev Patel", "dev.patel@acme-demo.com"),
    ("Emma Wilson", "emma.wilson@acme-demo.com"),
    ("Farid Ahmed", "farid.ahmed@acme-demo.com"),
]

# (name, description, owner, archived, [(member, role), ...])
PROJECTS = [
    ("Website Redesign", "New marketing site: design system, landing pages, CMS migration.", "Alice",
     False, [("Bilal", "admin"), ("Carla", "member"), ("Dev", "member"), ("Emma", "viewer")]),
    ("Mobile App v2", "Rebuild of the customer app with offline mode and push notifications.", "Bilal",
     False, [("Dev", "member"), ("Farid", "member"), ("Alice", "member")]),
    ("Internal Tooling", "Admin dashboards, deployment scripts and monitoring.", "Carla",
     False, [("Farid", "admin"), ("Emma", "member")]),
    ("2025 Marketing Campaign", "Finished campaign, kept for reference.", "Emma",
     True, [("Alice", "member")]),
]

# (project, title, assignee, status, priority, due_in_days, description)
TASKS = [
    ("Website Redesign", "Design system audit", "Carla", "done", "high", -20, "Inventory existing components and colours."),
    ("Website Redesign", "Homepage hero redesign", "Carla", "in_progress", "high", 3, "Three layout options for review."),
    ("Website Redesign", "Migrate blog to new CMS", "Dev", "in_progress", "medium", 10, "Includes redirect map for old URLs."),
    ("Website Redesign", "Accessibility pass (WCAG AA)", "Bilal", "todo", "high", 14, None),
    ("Website Redesign", "Write launch announcement", None, "todo", "low", 21, "Unassigned: needs an owner."),
    ("Website Redesign", "Fix broken footer links", "Dev", "todo", "medium", -2, "Overdue: reported by support."),
    ("Mobile App v2", "Offline sync prototype", "Dev", "in_progress", "high", 7, "Conflict resolution strategy first."),
    ("Mobile App v2", "Push notification service", "Farid", "todo", "high", 18, None),
    ("Mobile App v2", "Onboarding screens", "Alice", "done", "medium", -5, "Approved by design."),
    ("Mobile App v2", "Crash reporting integration", "Farid", "in_progress", "medium", 5, None),
    ("Mobile App v2", "Dark mode support", None, "todo", "low", 30, "Nice to have."),
    ("Mobile App v2", "App store screenshots", "Alice", "todo", "low", 25, None),
    ("Internal Tooling", "Deployment dashboard", "Farid", "in_progress", "high", 6, "Show last 10 deploys per service."),
    ("Internal Tooling", "Alert routing rules", "Emma", "todo", "medium", 12, None),
    ("Internal Tooling", "Database backup verification", "Farid", "done", "high", -9, "Restore tested end to end."),
    ("Internal Tooling", "Retire old cron server", "Carla", "cancelled", "low", -1, "Replaced by managed scheduler."),
    ("2025 Marketing Campaign", "Final results report", "Alice", "done", "medium", -40, None),
    ("2025 Marketing Campaign", "Archive creative assets", "Alice", "done", "low", -35, None),
]

# Extra edits, applied after creation, to build realistic audit history.
# (task title, actor, changes)
EDITS = [
    ("Homepage hero redesign", "Carla", {"priority": "high"}),  # already high: no-op, no audit entry
    ("Homepage hero redesign", "Alice", {"priority": "high", "title": "Homepage hero redesign (v2 brief)"}),
    ("Offline sync prototype", "Bilal", {"description": "Conflict resolution strategy first; CRDT vs last-write-wins."}),
    ("Deployment dashboard", "Carla", {"assignee_id": "Emma"}),
    ("Deployment dashboard", "Farid", {"assignee_id": "Farid", "priority": "medium"}),
    ("Fix broken footer links", "Dev", {"status": "in_progress"}),
]


def main() -> None:
    try:
        existing = client.get("/users", params={"limit": 1}).json()
    except httpx.HTTPError:
        sys.exit(f"Cannot reach the API at {API_URL}. Start it first: uvicorn app.main:app")
    if existing["total"] > 0:
        sys.exit("Database is not empty. Reset it first:  alembic downgrade base ; alembic upgrade head")

    users: dict[str, int] = {}
    for name, email in USERS:
        users[name.split()[0]] = call("POST", "/users", 201, json={"name": name, "email": email})["id"]
    print(f"Created {len(users)} users")

    projects: dict[str, int] = {}
    for name, desc, owner, archived, members in PROJECTS:
        p = call("POST", "/projects", 201, json={"owner_id": users[owner], "name": name, "description": desc})
        projects[name] = p["id"]
        for who, role in members:
            call("POST", f"/projects/{p['id']}/members", 201, json={"user_id": users[who], "role": role})
        if archived:
            call("PATCH", f"/projects/{p['id']}", 200, json={"is_archived": True})
    print(f"Created {len(projects)} projects with members (1 archived)")

    tasks: dict[str, dict[str, Any]] = {}
    for project, title, assignee, status, priority, days, desc in TASKS:
        owner = next(o for n, _, o, _, _ in PROJECTS if n == project)
        body: dict[str, Any] = {
            "project_id": projects[project], "title": title, "priority": priority,
            "description": desc, "due_date": due(days),
            "assignee_id": users[assignee] if assignee else None,
        }
        # Create as 'todo' by the owner, then move through real status updates so history exists.
        t = call("POST", "/tasks", 201, actor=users[owner], json=body)
        if status != "todo":
            path = ["in_progress", "done"] if status == "done" else [status]
            for step in path:
                t = call("PATCH", f"/tasks/{t['id']}", 200, actor=users[assignee or owner],
                         json={"version": t["version"], "status": step})
        tasks[title] = t
    print(f"Created {len(tasks)} tasks")

    for title, actor, changes in EDITS:
        t = next(v for k, v in tasks.items() if k == title or k.startswith(title))
        body = {k: (users[v] if k == "assignee_id" else v) for k, v in changes.items()}
        t = call("PATCH", f"/tasks/{t['id']}", 200, actor=users[actor], json={"version": t["version"], **body})
        tasks[t["title"]] = t
    print(f"Applied {len(EDITS)} follow-up edits")

    # A deleted task, so the audit log shows a deletion too.
    temp = call("POST", "/tasks", 201, actor=users["Bilal"],
                json={"project_id": projects["Mobile App v2"], "title": "Duplicate ticket (remove)"})
    call("DELETE", f"/tasks/{temp['id']}", 204, actor=users["Bilal"])

    totals = {
        "users": call("GET", "/users", 200)["total"],
        "projects": call("GET", "/projects", 200)["total"],
        "tasks": call("GET", "/tasks", 200)["total"],
        "audit entries": call("GET", "/audit-logs", 200)["total"],
    }
    print("\nDone. Database now holds: " + ", ".join(f"{v} {k}" for k, v in totals.items()))


if __name__ == "__main__":
    main()
