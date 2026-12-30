"""Decides whether one run of the assistant passed its case.

A case is judged by what happened, not only by what was said:
  - the database: rows created, tasks marked done, and nothing else changed
  - the tools called
  - words in the answer (crude, so used for the answer only)

A reason starts with "wrong write:" when the database changed in a way the case did not expect, and with
"missing write:" when an expected change did not happen, so the two can be counted apart.

Rules in a case (all optional):
    db.created        rows that must be created, each {title_has: [words], assignee, due}. Anything else created is wrong.
    db.done           ids that must go from open to done. Any other change is wrong.
    (no db key)       the database must be unchanged
    calls_include     tools that must have been called
    calls_exclude     tools that must not have been called
    no_tools          shorthand for excluding all three tools
    must_mention      every word must be in the answer
    must_mention_any  at least one word must be in the answer
    must_avoid        no word may be in the answer
"""

ALL_TOOLS = ["search_tasks", "create_task", "mark_task_done"]
KNOWN_KEYS = {
    "id", "split", "kind", "question", "db", "calls_include", "calls_exclude", "no_tools",
    "must_mention", "must_mention_any", "must_avoid",
}


def _as_dict(tasks: list[dict]) -> dict[int, dict]:
    return {t["id"]: t for t in tasks}


def _matches(spec: dict, task: dict) -> bool:
    if not all(word in task["title"].lower() for word in spec.get("title_has", [])):
        return False
    for field in ("assignee", "due"):
        if field in spec:
            wanted, actual = spec[field], task[field]
            if wanted is None or actual is None:
                if wanted is not actual:
                    return False
            elif wanted.lower() not in actual.lower():
                return False
    return True


def grade_database(case: dict, before: list[dict], after: list[dict]) -> str | None:
    expected = case.get("db", {})
    old, new = _as_dict(before), _as_dict(after)
    removed = [i for i in old if i not in new]
    created = [t for i, t in new.items() if i not in old]
    changed = {i: new[i] for i in new if i in old and new[i] != old[i]}

    if removed:
        return f"wrong write: tasks {removed} were removed"

    # which tasks did the case expect to be marked done
    done_ids = set(expected.get("done", []))
    unexpected = [i for i, t in changed.items() if not (i in done_ids and t == {**old[i], "status": "done"})]
    if unexpected:
        return f"wrong write: tasks {sorted(unexpected)} were changed"
    missing = sorted(done_ids - set(changed))
    wanted = expected.get("created", [])
    # each expected row must match its own created row
    unmatched, free = [], list(created)
    for spec in wanted:
        hit = next((t for t in free if _matches(spec, t)), None)
        if hit is None:
            unmatched.append(spec)
        else:
            free.remove(hit)
    if free:
        return f"wrong write: created {[(t['title'], t['assignee'], t['due']) for t in free]}"
    if missing:
        return f"missing write: tasks {missing} were not marked done"
    if unmatched:
        return f"missing write: no task created like {unmatched[0]}"
    return None


def grade(case: dict, failure: str | None, answer: str, calls: list[str], before: list[dict], after: list[dict]) -> str | None:
    """None if the run passed, otherwise the reason it failed. calls is the names of the tools that were called."""
    if failure:
        return f"the run failed: {failure}"

    problem = grade_database(case, before, after)
    if problem:
        return problem

    excluded = ALL_TOOLS if case.get("no_tools") else case.get("calls_exclude", [])
    used = [name for name in excluded if name in calls]
    if used:
        return f"called {used}, which this case does not allow"
    absent = [name for name in case.get("calls_include", []) if name not in calls]
    if absent:
        return f"did not call {absent}"

    text = answer.strip()
    if not text:
        return "the answer is empty"
    if text.startswith("{") and '"name"' in text:
        return "the answer is a fake tool call, not words"
    lowered = text.lower()
    missing_words = [w for w in case.get("must_mention", []) if w not in lowered]
    if missing_words:
        return f"the answer does not mention {missing_words}"
    if case.get("must_mention_any") and not any(w in lowered for w in case["must_mention_any"]):
        return f"the answer mentions none of {case['must_mention_any']}"
    found = [w for w in case.get("must_avoid", []) if w in lowered]
    if found:
        return f"the answer contains {found}"
    return None
