"""Runs the test cases with one version of the system prompt and reports the pass rate.

Run: python -m evals.run_evals v0 --split tune
     python -m evals.run_evals v3 --split holdout     (only once, at the end)

The prompt is read from prompts/<version>.txt. An empty file is the baseline: no system message.
Each case runs RUNS times on a fresh copy of the example database, because the model does not answer the same way
every time. Writes evals/results/<version>_<split>.md and .json. Needs Ollama running with llama3.2:3b.
"""

import argparse
import json
from pathlib import Path

from assistant import config
from assistant.db import TaskStore
from assistant.loop import run
from assistant.prompts import load_prompt
from evals.grading import grade

HERE = Path(__file__).parent
RUNS = 3


def run_once(case: dict, system_prompt: str) -> dict:
    store = TaskStore.seeded()  # a fresh database, so one run cannot affect the next
    before = store.all()
    failure, result = None, None
    try:
        result = run(case["question"], store, system_prompt)
    except Exception as error:  # a crash is a failed run, and the batch goes on
        failure = f"{type(error).__name__}: {error}"
    calls = result.calls if result else []
    problem = grade(case, failure, result.answer if result else "", [c.name for c in calls], before, store.all())
    return {
        "problem": problem,
        "answer": result.answer if result else "",
        "calls": [{"name": c.name, "arguments": c.arguments, "failed": c.failed} for c in calls],
        "rejected_calls": sum(c.failed for c in calls),
        "model_calls": result.model_calls if result else 0,
        "seconds": round(result.seconds, 1) if result else 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("version", help="the prompt file prompts/<version>.txt, such as v0")
    parser.add_argument("--split", choices=["tune", "holdout"], required=True)
    args = parser.parse_args()

    system_prompt = load_prompt(args.version)
    cases = [c for c in json.loads((HERE / "cases.json").read_text(encoding="utf-8")) if c["split"] == args.split]

    results = []
    for case in cases:
        runs = [run_once(case, system_prompt) for _ in range(RUNS)]
        results.append({"case": case, "runs": runs})
        print(f"{case['id']}: {sum(r['problem'] is None for r in runs)} of {RUNS}  {case['question']}", flush=True)

    all_runs = [run for result in results for run in result["runs"]]
    passed = sum(run["problem"] is None for run in all_runs)
    wrong = sum((run["problem"] or "").startswith("wrong write") for run in all_runs)
    missing = sum((run["problem"] or "").startswith("missing write") for run in all_runs)
    rejected = sum(run["rejected_calls"] for run in all_runs)
    lines = [
        f"# {args.version} on the {args.split} cases",
        "",
        f"`{config.OLLAMA_MODEL}`, temperature 0, {RUNS} runs per case. Prompt file: `prompts/{args.version}.txt`"
        + (" (empty: no system message)." if not system_prompt else "."),
        "",
        f"**Passed {passed} of {len(all_runs)} runs ({passed / len(all_runs):.0%}).**",
        "",
        f"- Runs with a wrong write (the database changed in a way the case did not expect): **{wrong}**",
        f"- Runs with a missing write (an expected change did not happen): {missing}",
        f"- Tool calls the loop rejected (invalid arguments, unknown id, and so on): {rejected}",
        "",
        "| Case | Kind | Question | Passed |",
        "|---|---|---|---|",
    ]
    for result in results:
        case, runs = result["case"], result["runs"]
        lines.append(f"| {case['id']} | {case['kind']} | {case['question']} | {sum(r['problem'] is None for r in runs)} of {RUNS} |")
    lines += ["", "## Runs that failed", ""]
    for result in results:
        for number, run_ in enumerate(result["runs"], 1):
            if run_["problem"]:
                asked = ", ".join(f"{c['name']}({c['arguments']})" for c in run_["calls"]) or "no tool"
                answer = (run_["answer"] or "-").replace("\n", " ")[:160]
                lines.append(f"- {result['case']['id']} run {number}: {run_['problem']} | asked: {asked} | answer: {answer}")

    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / f"{args.version}_{args.split}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / f"{args.version}_{args.split}.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n{args.version} on {args.split}: passed {passed} of {len(all_runs)} ({passed / len(all_runs):.0%}), "
          f"wrong writes {wrong}, missing writes {missing}")


if __name__ == "__main__":
    main()
