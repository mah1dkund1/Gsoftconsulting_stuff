"""Lab 3: runs Lab 1's tuning cases through the LangChain agent, with no system prompt.

Run: python run_cases.py        (about 7 minutes, needs Ollama running with llama3.2:3b)

The cases and the grader are Lab 1's, read from ../lab1_prompt_iteration, so the hand-written loop (Lab 1's v0)
and the LangChain agent are scored by exactly the same rules. Writes results/langchain_tune.md and .json.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
LAB1 = HERE.parent / "lab1_prompt_iteration"
sys.path.insert(0, str(LAB1))

import agent  # noqa: E402
from grading import grade  # noqa: E402

RUNS = 3


def run_once(question: str) -> dict:
    """One run of the LangChain agent. Returns what grade() needs."""
    try:
        result = agent.build_agent().invoke({"messages": [{"role": "user", "content": question}]})
    except Exception as error:  # a crash is a failed run, and the batch goes on
        return {"searched": [], "tool_errors": [], "answer": "", "failure": f"{type(error).__name__}: {error}"}
    messages = result["messages"]
    searched = [str(call["args"].get("assignee", "")) for m in messages if m.type == "ai" for call in m.tool_calls]
    tool_errors = [m.content for m in messages if m.type == "tool" and m.status == "error"]
    answer = messages[-1].content if messages[-1].type == "ai" else ""
    return {"searched": searched, "tool_errors": tool_errors, "answer": answer, "failure": None}


def main() -> None:
    cases = [c for c in json.loads((LAB1 / "cases.json").read_text(encoding="utf-8")) if c["split"] == "tune"]
    results = []
    for case in cases:
        runs = []
        for _ in range(RUNS):
            run = run_once(case["question"])
            runs.append({**run, "problem": grade(case, run)})
        results.append({"case": case, "runs": runs})
        print(f"{case['id']}: {sum(r['problem'] is None for r in runs)} of {RUNS}  {case['question']}", flush=True)

    total = sum(run["problem"] is None for result in results for run in result["runs"])
    count = sum(len(result["runs"]) for result in results)
    lines = [
        "# LangChain agent on the tuning cases",
        "",
        f"`{agent.OLLAMA_MODEL}`, {RUNS} runs per case, no system prompt. Same cases and grader as Lab 1.",
        "",
        f"**Passed {total} of {count} runs ({total / count:.0%}).**",
        "",
        "| Case | Kind | Question | Passed |",
        "|---|---|---|---|",
    ]
    for result in results:
        case, runs = result["case"], result["runs"]
        lines.append(f"| {case['id']} | {case['kind']} | {case['question']} | {sum(r['problem'] is None for r in runs)} of {RUNS} |")
    lines += ["", "## Runs that failed", ""]
    for result in results:
        for number, run in enumerate(result["runs"], 1):
            if run["problem"]:
                answer = (run["answer"] or "-").replace("\n", " ")[:200]
                lines.append(
                    f"- {result['case']['id']} run {number}: {run['problem']} | searched: {', '.join(run['searched']) or 'no tool'} | answer: {answer}"
                )
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / "langchain_tune.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "langchain_tune.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nLangChain agent: passed {total} of {count} ({total / count:.0%})")


if __name__ == "__main__":
    main()
