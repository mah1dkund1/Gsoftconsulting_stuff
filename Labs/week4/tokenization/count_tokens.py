"""Lab 1: tokens and input cost for the same content in English, Urdu and code.

Run: python count_tokens.py   (writes results.md)
Needs Ollama running with llama3.2:3b. Gemini is added when GEMINI_API_KEY is set.
"""

import os
from pathlib import Path

import httpx
import tiktoken

HERE = Path(__file__).parent
LLAMA = "llama3.2:3b"
GEMINI = "gemini-3.5-flash-lite"
GEMINI_USD_PER_MILLION_INPUT = 0.30  # paid-tier list price; check the pricing page before reporting
LANGUAGES = {"en": "English", "ur": "Urdu", "py": "Code (Python)"}


def llama_count(http: httpx.Client, text: str) -> int:
    # raw: no chat template, so only the text is counted (plus one start-of-text token).
    # keep_alive 0: unload afterwards, otherwise a cached prompt start is left out of the count.
    body = {"model": LLAMA, "prompt": text, "raw": True, "stream": False, "keep_alive": 0, "options": {"num_predict": 1}}
    response = http.post("http://127.0.0.1:11434/api/generate", json=body, timeout=300)
    response.raise_for_status()
    return response.json()["prompt_eval_count"]


def gemini_count(http: httpx.Client, text: str, key: str) -> int:
    response = http.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI}:countTokens",
        json={"contents": [{"parts": [{"text": text}]}]},
        headers={"x-goog-api-key": key},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["totalTokens"]


def main() -> None:
    encoders = {name: tiktoken.get_encoding(name) for name in ("cl100k_base", "o200k_base")}
    key = os.environ.get("GEMINI_API_KEY")

    with httpx.Client() as http:
        counters = {name: (lambda t, e=e: len(e.encode(t))) for name, e in encoders.items()}
        counters[LLAMA] = lambda t: llama_count(http, t)
        if key:
            counters[GEMINI] = lambda t: gemini_count(http, t, key)

        chars = dict.fromkeys(LANGUAGES, 0)
        totals = {name: dict.fromkeys(LANGUAGES, 0) for name in counters}
        for lang in LANGUAGES:
            for path in sorted((HERE / "samples").glob(f"*.{lang}.txt")):
                text = path.read_text(encoding="utf-8").strip()
                chars[lang] += len(text)
                for name, count in counters.items():
                    totals[name][lang] += count(text)

    def row(label, values):
        return f"| {label} | " + " | ".join(str(v) for v in values) + " |"

    header = [row("Tokenizer", LANGUAGES.values()), "|---" * 4 + "|"]
    lines = ["# Lab 1: tokenization", "", "Totals over 3 samples per language.", "", "## Tokens", "", *header]
    lines.append(row("characters (for reference)", chars.values()))
    lines += [row(name, t.values()) for name, t in totals.items()]
    lines += ["", "## Tokens compared with English", "", *header]
    lines += [row(name, (f"{t[lang] / t['en']:.2f}x" for lang in LANGUAGES)) for name, t in totals.items()]
    lines += ["", "## Characters per token", "", *header]
    lines += [row(name, (f"{chars[lang] / t[lang]:.1f}" for lang in LANGUAGES)) for name, t in totals.items()]
    lines += [
        "",
        f"## Input cost of 1 million such requests at ${GEMINI_USD_PER_MILLION_INPUT:.2f} per million tokens",
        "",
        "One request = one average sample. Unless the row is Gemini's own, this is an estimate: "
        "another model's token counts at Gemini's price.",
        "",
        *header,
    ]
    # average tokens per sample * 1M requests / 1M tokens per price unit
    lines += [row(name, (f"${t[lang] / 3 * GEMINI_USD_PER_MILLION_INPUT:.2f}" for lang in LANGUAGES)) for name, t in totals.items()]
    report = "\n".join(lines) + "\n"
    (HERE / "results.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
