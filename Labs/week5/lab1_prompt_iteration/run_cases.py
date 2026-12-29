"""Lab 1: runs the test cases with one version of the system prompt and reports the pass rate.

Run: python run_cases.py v0 --split tune
     python run_cases.py v2 --split holdout     (only once, at the end)

The prompt is read from prompts/<version>.txt. An empty file is the baseline: no system message at all.
Each case runs RUNS times, because the model does not answer the same way every time.
Writes results/<version>_<split>.md and .json. Needs Ollama running with llama3.2:3b.
"""

import argparse
import contextlib
import io
import json
from pathlib import Path

import assistant
from grading import grade

HERE = Path(__file__).parent
RUNS = 3


def run_once(question: str, system_prompt: str) -> dict:
    """One run of the assistant. Returns what grade() needs."""
    searched, seen = [], []
    real_chat = assistant.chat

    def spy(messages, tools):
        seen[:] = [messages]  # the loop keeps adding to this same list
        reply = real_chat(messages, tools)
        for tool_call in reply["message"].get("tool_calls") or []:
            arguments = tool_call["function"].get("arguments")
            searched.append(str(arguments.get("assignee", "")) if isinstance(arguments, dict) else "")
        return reply

    assistant.chat = spy
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            answer = assistant.run(question, system_prompt=system_prompt)
        failure = None
    except Exception as error:  # a crash is a failed run, and the batch goes on
        answer, failure = "", f"{type(error).__name__}: {error}"
    finally:
        assistant.chat = real_chat

    messages = seen[0] if seen else []
    tool_errors = [m["content"] for m in messages if m["role"] == "tool" and '"error"' in m["content"]]
    return {"searched": searched, "tool_errors": tool_errors, "answer": answer, "failure": failure}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("version", help="the prompt file prompts/<version>.txt, such as v0")
    parser.add_argument("--split", choices=["tune", "holdout"], required=True)
    args = parser.parse_args()

    system_prompt = (HERE / "prompts" / f"{args.version}.txt").read_text(encoding="utf-8").strip()
    cases = [c for c in json.loads((HERE / "cases.json").read_text(encoding="utf-8")) if c["split"] == args.split]

    results = []
    for case in cases:
        runs = []
        for _ in range(RUNS):
            run = run_once(case["question"], system_prompt)
            runs.append({**run, "problem": grade(case, run)})
        results.append({"case": case, "runs": runs})
        passed = sum(run["problem"] is None for run in runs)
        print(f"{case['id']}: {passed} of {RUNS}  {case['question']}", flush=True)

    total = sum(run["problem"] is None for result in results for run in result["runs"])
    count = sum(len(result["runs"]) for result in results)
    lines = [
        f"# {args.version} on the {args.split} cases",
        "",
        f"`{assistant.OLLAMA_MODEL}`, {RUNS} runs per case. Prompt file: `prompts/{args.version}.txt`"
        + (" (empty: no system message)." if not system_prompt else "."),
        "",
        f"**Passed {total} of {count} runs ({total / count:.0%}).**",
        "",
        "| Case | Kind | Question | Passed |",
        "|---|---|---|---|",
    ]
    for result in results:
        case, runs = result["case"], result["runs"]
        passed = sum(run["problem"] is None for run in runs)
        lines.append(f"| {case['id']} | {case['kind']} | {case['question']} | {passed} of {RUNS} |")
    lines += ["", "## Runs that failed", ""]
    for result in results:
        for number, run in enumerate(result["runs"], 1):
            if run["problem"]:
                answer = (run["answer"] or "-").replace("\n", " ")[:200]
                asked = ", ".join(run["searched"]) or "no tool"
                lines.append(f"- {result['case']['id']} run {number}: {run['problem']} | searched: {asked} | answer: {answer}")

    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / f"{args.version}_{args.split}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / f"{args.version}_{args.split}.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"\n{args.version} on {args.split}: passed {total} of {count} ({total / count:.0%})")


if __name__ == "__main__":
    main()
