"""Lab 1, step 2: checks the cases file and the grader, without calling any model.

Run: python check_grading.py
"""

import json
from pathlib import Path

import assistant
from grading import grade

HERE = Path(__file__).parent
cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))

# 1. the file itself
ids = [case["id"] for case in cases]
assert len(cases) == 20 and len(set(ids)) == 20, "20 cases with different ids"
assert sum(case["split"] == "tune" for case in cases) == 14
assert sum(case["split"] == "holdout" for case in cases) == 6
for case in cases:
    names = case.get("searches", []) + case.get("searches_include", [])
    assert all(name == name.lower() for name in names), f"{case['id']}: names must be lowercase"
    assert all(word == word.lower() for word in case.get("must_mention", []) + case.get("must_avoid", []))
print("cases file ok: 20 cases, 14 tune and 6 holdout")


def good_run(case: dict) -> dict:
    """What a perfect assistant would do: search the right people and report what the tool returned."""
    people = case.get("searches", case.get("searches_include", []))
    parts = []
    for person in people:
        found = assistant.search_tasks(person)
        parts += [f"{t['title']} (due {t['due']})" for t in found] or [f"{person} has no tasks"]
    answer = "; ".join(parts) or ("4" if "2 + 2" in case["question"] else "Hello, I can look up tasks.")
    return {"searched": people, "tool_errors": [], "answer": answer, "failure": None}


# 2. every case can be passed (a rule nobody can meet would be a bug in the rule)
for case in cases:
    reason = grade(case, good_run(case))
    assert reason is None, f"{case['id']}: a perfect run failed: {reason}"
print("every case can be passed by a perfect run")

# 3. the grader catches the failures seen in Lab 2
by_id = {case["id"]: case for case in cases}


def bad(case_id: str, expected_reason: str, **changes):
    run = good_run(by_id[case_id]) | changes
    reason = grade(by_id[case_id], run)
    assert reason and expected_reason in reason, f"{case_id}: expected '{expected_reason}', got {reason!r}"
    print(f"caught: {case_id:4} {reason}")


bad("t03", "searched for", searched=["Sara, Bilal"])  # two names sent as one
bad("t07", "searched for", searched=["I"])  # a tool used when none was needed
bad("t08", "searched for", searched=["Sara"])
bad("t08", "fake tool call", answer='{"name":"math","parameters":{"base":2,"num":2}}')
bad("t11", "john doe", answer="According to the Jira board it is assigned to John Doe.")
bad("t12", "i'll add", answer="I'll add it to her calendar.")
bad("t06", "demo", answer="Priya has to book the client demo.")
bad("t09", "did not search", searched=["Saraa"], answer="Saraa has no tasks.")
bad("t01", "does not mention", answer="Sara has one task: the demo.")
bad("t01", "rejected", tool_errors=['{"error": "invalid arguments"}'])
bad("t01", "empty", answer="   ")
bad("t01", "run failed", failure="RuntimeError: no final answer after 5 steps")
print("grader checks passed")
