"""Play by typing freely, with Gemini as the narrator:  python play_ai.py"""

from pathlib import Path

import httpx

from game.case_loader import load_case
from game.engine import Game
from game.gemini import GeminiClient, GeminiSettings
from game.logging_setup import setup_logging
from game.loop import run_turn

ROOT = Path(__file__).parent
PROMPT_PATH = ROOT / "prompts" / "game_master" / "v1.txt"


def main() -> None:
    setup_logging(ROOT / "logs" / "game.jsonl")
    game = Game(load_case(ROOT / "cases" / "andheri_haveli.json"))
    narrator = GeminiClient(GeminiSettings())
    system_prompt = PROMPT_PATH.read_text(encoding="utf-8")

    print(f"\n{game.case.title}\n\n{game.case.intro}\n\nType anything in English or Roman Urdu, or quit.")
    while True:
        try:
            text = input(f"\n[oil {game.oil_left}] > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() == "quit":
            break
        if not text:
            continue
        try:
            print(run_turn(game, text, system_prompt, narrator))
        except httpx.HTTPError:  # no internet, too slow, or Gemini is busy
            print("The haveli has gone silent. Wait a moment and try again.")
    print(f"\n{narrator.total_calls} AI calls, {narrator.total_tokens} tokens, ${narrator.total_cost:.4f} at paid prices.")


if __name__ == "__main__":
    main()
