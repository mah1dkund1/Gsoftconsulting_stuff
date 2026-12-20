"""Lab 2: how much does the same prompt's output vary with temperature?

Run: python run_temperature.py   (writes results.md and outputs.json)
Needs Ollama running with llama3.2:3b.
"""

import json
from collections import Counter
from difflib import SequenceMatcher
from itertools import combinations
from pathlib import Path
from statistics import mean

import httpx

HERE = Path(__file__).parent
MODEL = "llama3.2:3b"
TEMPERATURES = (0.0, 0.7, 1.5)
RUNS = 10


def generate(http: httpx.Client, system: str, notes: str, temperature: float, seed: int) -> str:
    body = {
        "model": MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": notes}],
        "stream": False,
        # a different seed per run, the same seeds on every execution, so the lab can be repeated
        "options": {"temperature": temperature, "seed": seed, "num_predict": 400},
    }
    response = http.post("http://127.0.0.1:11434/api/chat", json=body, timeout=300)
    response.raise_for_status()
    return response.json()["message"]["content"].strip()


def parse_tasks(text: str) -> list[dict] | None:
    """The tasks, or None if the reply is not exactly the JSON shape that was asked for."""
    try:
        data = json.loads(text)
        tasks = data["tasks"]
        if set(data) != {"tasks"} or any(set(t) != {"title", "assignee", "due"} for t in tasks):
            return None
    except (ValueError, KeyError, TypeError):
        return None
    return tasks


def measure(replies: list[str]) -> dict[str, str]:
    parsed = [parse_tasks(r) for r in replies]
    valid = [p for p in parsed if p is not None]
    assignments = Counter(json.dumps([t["assignee"] for t in tasks]) for tasks in valid)
    return {
        "Different replies": f"{len(set(replies))} of {len(replies)}",
        "Most common reply": f"{Counter(replies).most_common(1)[0][1]} of {len(replies)}",
        "Average similarity between replies": f"{mean(SequenceMatcher(None, a, b).ratio() for a, b in combinations(replies, 2)):.0%}",
        "Valid JSON in the asked shape": f"{len(valid)} of {len(replies)}",
        "Tasks found (valid replies)": ", ".join(f"{n} tasks: {c}x" for n, c in sorted(Counter(map(len, valid)).items())) or "-",
        "Different assignee lists": str(len(assignments)),
        "Reply length in characters": f"{min(map(len, replies))} to {max(map(len, replies))}",
    }


def main() -> None:
    system = (HERE / "prompt.txt").read_text(encoding="utf-8").strip()
    notes = (HERE / "notes.txt").read_text(encoding="utf-8").strip()

    outputs, columns = {}, {}
    with httpx.Client() as http:
        for temperature in TEMPERATURES:
            outputs[str(temperature)] = [generate(http, system, notes, temperature, seed) for seed in range(1, RUNS + 1)]
            columns[temperature] = measure(outputs[str(temperature)])
            print(f"temperature {temperature} done", flush=True)

    lines = [
        "# Lab 2: temperature",
        "",
        f"`{MODEL}`, {RUNS} runs per temperature, same prompt and notes.",
        "",
        "| Measure | " + " | ".join(f"Temperature {t}" for t in TEMPERATURES) + " |",
        "|---" * (len(TEMPERATURES) + 1) + "|",
    ]
    for name in columns[TEMPERATURES[0]]:
        lines.append(f"| {name} | " + " | ".join(columns[t][name] for t in TEMPERATURES) + " |")
    (HERE / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (HERE / "outputs.json").write_text(json.dumps(outputs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
