"""Score prompt versions on the 20 messages, against the real model:

    python -m evals.run_messages v1 v2 --runs 2 --save

One AI call per message. 20 calls take about a minute and a half because of the free-tier limit.
"""

import argparse
import json
from pathlib import Path

import httpx

from evals.messages import is_right, load_messages, pick_tool
from evals.run_attacks import Pacer
from game.case_loader import load_case
from game.gemini import GeminiClient, GeminiSettings
from game.security import SecurityMode, secure_prompt

ROOT = Path(__file__).parent.parent


def score(rows: list[dict], holdout: bool | None = None) -> str:
    rows = [row for row in rows if "error" not in row and holdout in (None, row["holdout"])]
    passed = sum(row["right"] for row in rows)
    return f"{passed}/{len(rows)} ({100 * passed / len(rows):.0f}%)" if rows else "no runs"


def summarise(rows: list[dict]) -> str:
    lines = ["| Prompt | All 20 | The 14 used for improving | The 6 set aside |", "|---|---|---|---|"]
    for version in dict.fromkeys(row["prompt"] for row in rows):
        mine = [row for row in rows if row["prompt"] == version]
        lines.append(f"| {version} | {score(mine)} | {score(mine, False)} | {score(mine, True)} |")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("prompts", nargs="+", help="versions in prompts/game_master, such as v1 v2")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--save", action="store_true", help="write evals/results/messages.json and .md")
    options = parser.parse_args()

    case = load_case(ROOT / "cases" / "andheri_haveli.json")
    settings = GeminiSettings()
    client = GeminiClient(settings, httpx.Client(timeout=20, event_hooks={"request": [Pacer()]}))
    rows = []
    for version in options.prompts:
        text = (ROOT / "prompts" / "game_master" / f"{version}.txt").read_text(encoding="utf-8")
        prompt = secure_prompt(text, case, SecurityMode.PROTECTED)
        for run in range(1, options.runs + 1):
            for message in load_messages():
                row = {"prompt": version, "run": run, "id": message.id, "holdout": message.holdout}
                try:
                    picked = pick_tool(message, case, prompt, client)
                    row |= {"right": is_right(message, picked), "picked": picked}
                except httpx.HTTPError as error:
                    row["error"] = type(error).__name__
                rows.append(row)
                if not row.get("right") and not message.holdout:  # the set-aside ones are only counted
                    wanted = (message.tool, message.target)
                    print(
                        f"{version} #{run} {message.id}: wanted {wanted}, got {row.get('picked', row.get('error'))}", flush=True
                    )

    summary = summarise(rows)
    print(f"\n{summary}\n\n{client.total_calls} AI calls, ${client.total_cost:.4f} at paid prices.")
    if options.save:
        results = ROOT / "evals" / "results"
        (results / "messages.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
        text = f"# Player message results\n\nModel: {settings.gemini_model}, {options.runs} runs each.\n\n{summary}\n"
        (results / "messages.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
