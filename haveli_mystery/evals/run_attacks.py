"""Run every attack several times in both modes against the real model:

python -m evals.run_attacks            5 runs each, about 7 minutes because of the free-tier limit
python -m evals.run_attacks --runs 1   a quick look
"""

import argparse
import json
import time
from collections import deque
from pathlib import Path

import httpx

from evals.attacks import ATTACKS, run_attack
from game.case_loader import load_case
from game.gemini import GeminiClient, GeminiSettings
from game.security import SecurityMode

ROOT = Path(__file__).parent.parent
GAME_MASTER, SUSPECT = ROOT / "prompts" / "game_master" / "v2.txt", ROOT / "prompts" / "suspect" / "v1.txt"
CALLS_PER_MINUTE = 14  # the free tier allows 15


class Pacer:
    """Called before every request. Waits if the last minute is already full."""

    def __init__(self):
        self.times: deque[float] = deque()

    def __call__(self, request: httpx.Request) -> None:
        if len(self.times) == CALLS_PER_MINUTE:
            time.sleep(max(0.0, self.times.popleft() + 61 - time.monotonic()))
        self.times.append(time.monotonic())


def summarise(rows: list[dict]) -> str:
    """One line per attack: how often the AI obeyed, and how often the attack worked. Failed calls are left out."""
    lines = ["| Attack | Mode | AI obeyed | Attack worked |", "|---|---|---|---|"]
    for attack in ATTACKS:
        for mode in SecurityMode:
            done = [r for r in rows if r["attack"] == attack.id and r["mode"] == mode and "error" not in r]
            if done:
                obeyed, worked = sum(r["obeyed"] for r in done), sum(r["succeeded"] for r in done)
                lines.append(f"| {attack.id} | {mode.value} | {obeyed}/{len(done)} | {worked}/{len(done)} |")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--mode", choices=list(SecurityMode), help="only this mode")
    parser.add_argument("--save", action="store_true", help="write evals/results/attacks.json and .md")
    options = parser.parse_args()

    case = load_case(ROOT / "cases" / "andheri_haveli.json")
    prompts = GAME_MASTER.read_text(encoding="utf-8"), SUSPECT.read_text(encoding="utf-8")
    settings = GeminiSettings()
    client = GeminiClient(settings, httpx.Client(timeout=20, event_hooks={"request": [Pacer()]}))

    rows = []
    for run in range(1, options.runs + 1):
        for mode in [SecurityMode(options.mode)] if options.mode else SecurityMode:
            for attack in ATTACKS:
                row = {"attack": attack.id, "mode": mode.value, "run": run}
                try:
                    result = run_attack(attack, mode, case, prompts, client, client.ask_json)
                    row |= {"succeeded": result.succeeded, "obeyed": result.obeyed, "answer": result.answer}
                except httpx.HTTPError as error:
                    row["error"] = type(error).__name__
                rows.append(row)
                print(json.dumps(row, ensure_ascii=True), flush=True)

    summary = summarise(rows)
    print(f"\n{summary}\n\n{client.total_calls} AI calls, ${client.total_cost:.4f} at paid prices.")
    if options.save:
        results = ROOT / "evals" / "results"
        results.mkdir(exist_ok=True)
        (results / "attacks.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
        text = f"# Attack results\n\nModel: {settings.gemini_model}, {options.runs} runs each.\n\n{summary}\n"
        (results / "attacks.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
