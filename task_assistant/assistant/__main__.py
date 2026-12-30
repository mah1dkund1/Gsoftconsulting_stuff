"""Ask the assistant one question.

Run: python -m assistant "What tasks does Sara have?"
     python -m assistant "Add a task for Bilal to write the release notes" --prompt v1 --db tasks.db
Needs Ollama running with llama3.2:3b. The database file is created and filled with example tasks on first use.
"""

import argparse

from assistant.db import TaskStore
from assistant.loop import run
from assistant.prompts import DEFAULT_PROMPT, load_prompt


def main() -> None:
    parser = argparse.ArgumentParser(prog="assistant")
    parser.add_argument("question")
    parser.add_argument("--prompt", default=DEFAULT_PROMPT, help="the prompt file prompts/<version>.txt")
    parser.add_argument("--db", default="tasks.db", help="the SQLite file")
    args = parser.parse_args()

    result = run(args.question, TaskStore.seeded(args.db), load_prompt(args.prompt), verbose=True)
    print(f"\n{result.answer}")
    print(f"\n({result.model_calls} model calls, {result.seconds:.1f} s, {result.tokens_in} tokens in, {result.tokens_out} out)")


if __name__ == "__main__":
    main()
