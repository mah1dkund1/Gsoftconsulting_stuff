"""Lab 1: decides whether one run of the assistant passed its case.

A run is a dict:
    searched:    the assignee strings the model asked search_tasks for
    tool_errors: tool results that were errors (a rejected call, for example)
    answer:      the final answer, or "" if there was none
    failure:     None, or the text of an exception that stopped the run

Rules in a case (all optional except the question):
    searches          exactly these people were searched for, no more and no fewer
    searches_include  at least these people were searched for
    must_mention      every word must be in the answer
    must_avoid        no word may be in the answer
These checks are crude word checks. They miss some wrong answers and can fail a right one that is worded differently.
"""


def grade(case: dict, run: dict) -> str | None:
    """None if the run passed, otherwise the reason it failed."""
    if run["failure"]:
        return f"the run failed: {run['failure']}"

    answer = run["answer"].strip()
    if not answer:
        return "the answer is empty"
    if answer.startswith("{") and '"name"' in answer:
        return "the answer is a fake tool call, not words"
    if run["tool_errors"]:
        return "a tool call was rejected"

    searched = {name.strip().lower() for name in run["searched"]}
    if "searches" in case and searched != set(case["searches"]):
        return f"searched for {sorted(searched)}, expected {sorted(case['searches'])}"
    missing_people = [name for name in case.get("searches_include", []) if name not in searched]
    if missing_people:
        return f"did not search for {missing_people}, searched for {sorted(searched)}"

    text = answer.lower()
    missing = [word for word in case.get("must_mention", []) if word not in text]
    if missing:
        return f"the answer does not mention {missing}"
    found = [word for word in case.get("must_avoid", []) if word in text]
    if found:
        return f"the answer contains {found}"
    return None
