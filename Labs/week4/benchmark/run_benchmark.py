"""Lab 3: latency, cost and quality of the task extraction on 2-3 models.

Run: python run_benchmark.py   (writes results.md)
Uses the API's own prompt, schema and model clients. Gemini is included when
meeting_notes_api/.env (or the environment) has GEMINI_API_KEY.
"""

import asyncio
import json
import sys
import time
from collections import Counter
from pathlib import Path
from statistics import median

import httpx

HERE = Path(__file__).parent
API = HERE.parents[1] / "meeting_notes_api"
sys.path.insert(0, str(API))

from pydantic import ValidationError  # noqa: E402

from app.config import PROVIDER_DEFAULTS, Settings  # noqa: E402
from app.errors import ProviderError  # noqa: E402
from app.llm import build_llm_client  # noqa: E402
from app.llm.base import Message  # noqa: E402
from app.prompts import SYSTEM_PROMPT, user_prompt  # noqa: E402
from app.schemas import ExtractionResult  # noqa: E402

RUNS = 5  # per note
GEMINI_PAUSE_SECONDS = 4  # stays under the free tier's requests-per-minute limit
# paid list price used to show what the same traffic would cost on a hosted model
GEMINI_PRICES = PROVIDER_DEFAULTS["gemini"][2:]


async def call(client, notes: str, timeout: float):
    return await client.complete(
        SYSTEM_PROMPT,
        [Message("user", user_prompt(notes))],
        schema=ExtractionResult.model_json_schema(),
        max_tokens=1024,
        timeout=timeout,
    )


async def benchmark(client, settings: Settings, cases: list[dict]) -> dict[str, str]:
    pause = GEMINI_PAUSE_SECONDS if settings.llm_provider == "gemini" else 0
    # first call separately: for a local model it includes loading it into memory
    started = time.perf_counter()
    await call(client, cases[0]["notes"], 600)
    first = time.perf_counter() - started

    latencies, inputs, outputs = [], [], []
    valid = right_count = right_people = errors = 0
    for case in cases:
        for _ in range(RUNS):
            await asyncio.sleep(pause)
            started = time.perf_counter()
            try:
                response = await call(client, case["notes"], settings.llm_timeout_seconds)
            except ProviderError as exc:
                errors += 1
                print(f"  {client.model}: {exc}")
                continue
            latencies.append(time.perf_counter() - started)
            inputs.append(response.input_tokens)
            outputs.append(response.output_tokens)
            try:
                tasks = ExtractionResult.model_validate_json(response.text).tasks
            except ValidationError:
                continue
            valid += 1
            right_count += len(tasks) == len(case["assignees"])
            right_people += Counter(t.assignee for t in tasks) == Counter(case["assignees"])

    if not latencies:
        raise ProviderError("every call failed")
    total = len(cases) * RUNS
    avg_in, avg_out = sum(inputs) / len(inputs), sum(outputs) / len(outputs)

    def cost_per_thousand(input_price, output_price):
        return f"${(avg_in * input_price + avg_out * output_price) / 1000:.3f}"

    return {
        "First call (includes loading)": f"{first:.1f} s",
        "Median latency": f"{median(latencies):.1f} s",
        "Slowest": f"{max(latencies):.1f} s",
        "Average input / output tokens": f"{avg_in:.0f} / {avg_out:.0f}",
        "Failed calls": f"{errors} of {total}",
        "Valid output": f"{valid} of {total}",
        "Right number of tasks": f"{right_count} of {total}",
        "Right assignees": f"{right_people} of {total}",
        "Cost per 1,000 requests": cost_per_thousand(settings.input_price_per_million, settings.output_price_per_million),
        "Same tokens at Gemini list price": cost_per_thousand(*GEMINI_PRICES),
    }


async def main() -> None:
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    env = API / ".env"
    models = [("ollama", "llama3.2:1b"), ("ollama", "llama3.2:3b")]
    if Settings(_env_file=env, llm_provider="gemini").gemini_api_key:
        models.append(("gemini", PROVIDER_DEFAULTS["gemini"][0]))
    else:
        print("No GEMINI_API_KEY: benchmarking the local models only.")

    columns = {}
    async with httpx.AsyncClient() as http:
        for provider, model in models:
            settings = Settings(_env_file=env, llm_provider=provider, llm_model=model)
            try:
                columns[model] = await benchmark(build_llm_client(settings, http), settings, cases)
            except ProviderError as exc:
                print(f"{model} skipped: {exc}")
                continue
            print(f"{model} done", flush=True)

    lines = [
        "# Lab 3: benchmark",
        "",
        f"{len(cases)} meeting notes, {RUNS} runs each, temperature 0.",
        "",
        "| Measure | " + " | ".join(columns) + " |",
        "|---" * (len(columns) + 1) + "|",
    ]
    for name in next(iter(columns.values())):
        lines.append(f"| {name} | " + " | ".join(c[name] for c in columns.values()) + " |")
    (HERE / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    asyncio.run(main())
