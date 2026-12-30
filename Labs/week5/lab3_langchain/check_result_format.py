"""Lab 3: does the shape of the tool result explain why the LangChain agent scored lower than the hand-written loop?

The hand-written loop gives the model {"result": [...]}. LangChain gives it the bare list. This runs the three cases
that differed (t03, t09, t11), 3 runs each, with the bare list and then with the {"result": [...]} wrapper.

Run: python check_result_format.py    (about 5 minutes, needs Ollama running with llama3.2:3b)
This is a small exploratory check, not part of the main comparison.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
LAB1 = HERE.parent / "lab1_prompt_iteration"
sys.path.insert(0, str(LAB1))
sys.path.insert(0, str(HERE))  # first, so that run_cases is this folder's, not Lab 1's

import agent  # noqa: E402
import run_cases  # noqa: E402
from grading import grade  # noqa: E402

CASES = ["t03", "t09", "t11"]
RUNS = 3

cases = {c["id"]: c for c in json.loads((LAB1 / "cases.json").read_text(encoding="utf-8"))}
bare = agent.search_tasks.func


def wrapped(assignee):
    return {"result": bare(assignee)}


for label, func in [("bare list (LangChain default)", bare), ('wrapped as {"result": [...]}', wrapped)]:
    agent.search_tasks.func = func
    passed = {}
    for case_id in CASES:
        runs = [run_cases.run_once(cases[case_id]["question"]) for _ in range(RUNS)]
        passed[case_id] = sum(grade(cases[case_id], run) is None for run in runs)
    print(f"{label:34} " + "  ".join(f"{k}: {v} of {RUNS}" for k, v in passed.items()), flush=True)
agent.search_tasks.func = bare
