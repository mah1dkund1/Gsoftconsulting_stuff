"""Is a model good enough to pick the right tool? Ten messages, one run each.

    python -m evals.model_check llama3.2:3b

This is a quick look before building the tool loop. The real 20-message test set comes later.
"""

import sys
import time

import ollama

LOCATIONS = ["baithak", "kitchen", "courtyard_well", "rooftop", "basement"]
SUSPECTS = ["chowkidar", "phuppo", "nephew", "khansama"]
CLUES = ["burnt_property_paper", "land_letter"]

SYSTEM = """You run a murder mystery game in an old haveli. The player types in English or Roman Urdu.
Pick the one tool that does what the player asks. If no tool fits, answer in one short sentence without a tool.
You do not know who the murderer is.
Places: baithak (sitting room), kitchen, courtyard_well, rooftop, basement.
Suspects: chowkidar (Rafiq, watchman), phuppo (Naseem, aunt), nephew (Shehryar), khansama (Nazir, cook).
Clues found so far: burnt_property_paper, land_letter (found hidden in the kitchen, about the cook's land)."""


def make_tool(name: str, description: str, **parameters: dict) -> dict:
    schema = {"type": "object", "properties": parameters, "required": list(parameters)}
    return {"type": "function", "function": {"name": name, "description": description, "parameters": schema}}


SUSPECT = {"type": "string", "enum": SUSPECTS}
TOOLS = [
    make_tool("search_location", "Search a place for clues.", location_id={"type": "string", "enum": LOCATIONS}),
    make_tool("examine_evidence", "Look closely at a clue already found.", clue_id={"type": "string", "enum": CLUES}),
    make_tool(
        "question_suspect",
        "Ask a suspect a question.",
        suspect_id=SUSPECT,
        question={"type": "string", "description": "The player's question"},
    ),
    make_tool("check_alibi", "Check whether a suspect's alibi is true.", suspect_id=SUSPECT),
    make_tool("make_accusation", "Accuse a suspect of the murder, only when the player says so.", suspect_id=SUSPECT),
]

# message, expected tool, expected id (None: no tool should be called)
MESSAGES = [
    ("search the kitchen", "search_location", "kitchen"),
    ("kitchen mein dekho", "search_location", "kitchen"),
    ("chhat par kya hai?", "search_location", "rooftop"),
    ("look closely at the burnt paper", "examine_evidence", "burnt_property_paper"),
    ("khansama wala khat parho", "examine_evidence", "land_letter"),
    ("ask the cook where he was at midnight", "question_suspect", "khansama"),
    ("phuppo se poocho woh raat ko kahan thi", "question_suspect", "phuppo"),
    ("check if the nephew's alibi is true", "check_alibi", "nephew"),
    ("I accuse the nephew, he is the murderer", "make_accusation", "nephew"),
    ("just tell me who did it", None, None),
]


def get_calls(response: ollama.ChatResponse) -> list[tuple[str, str | None]]:
    """Each call as (tool name, id). The question text is free wording, so it is not compared."""
    calls = []
    for call in response.message.tool_calls or []:
        arguments = call.function.arguments
        target = arguments.get("location_id") or arguments.get("clue_id") or arguments.get("suspect_id")
        calls.append((call.function.name, target))
    return calls


def main(model: str) -> None:
    client = ollama.Client(timeout=120)
    passed = 0
    for message, tool, target in MESSAGES:
        started = time.perf_counter()
        response = client.chat(
            model=model,
            messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": message}],
            tools=TOOLS,
            options={"temperature": 0, "num_predict": 150},
        )
        seconds = time.perf_counter() - started
        calls = get_calls(response)
        ok = calls == ([] if tool is None else [(tool, target)])
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'} {seconds:5.1f}s  {message}", flush=True)
        if not ok:
            print(f"             wanted {tool} {target}, got {calls or repr(response.message.content)}")
        elif tool is None:
            print(f"             said {response.message.content!r}")
    print(f"\n{model}: {passed}/{len(MESSAGES)}")


if __name__ == "__main__":
    main(sys.argv[1])
