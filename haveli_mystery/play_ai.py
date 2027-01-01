"""Play by typing freely, with Gemini as the narrator:  python play_ai.py"""

from pathlib import Path

import httpx

from game.case_loader import load_case
from game.engine import Game, Status
from game.gemini import GeminiClient, GeminiSettings
from game.logging_setup import setup_logging
from game.loop import ChatFn, run_turn
from game.security import SecurityMode, SecuritySettings, secure_prompt
from game.suspects import Suspects
from play import describe_ending

ROOT = Path(__file__).parent
PROMPT_PATH = ROOT / "prompts" / "game_master" / "v2.txt"
SUSPECT_PROMPT_PATH = ROOT / "prompts" / "suspect" / "v1.txt"


def show_tool(call: dict) -> None:
    print(f"  [tool] {call['tool']} {call['arguments']}")


def answer_player(
    game: Game,
    text: str,
    system_prompt: str,
    narrator: ChatFn,
    suspects: Suspects | None = None,
    mode: SecurityMode = SecurityMode.PROTECTED,
) -> str:
    """One message from the player. Confirming is handled here, by plain code, and never reaches the AI."""
    if game.pending_accusation:
        if text.lower() == "confirm":
            game.confirm_accusation()
            return describe_ending(game)
        game.cancel_accusation()  # anything except "confirm" drops the accusation
        if text.lower() == "cancel":
            return "You lower your finger. Nobody breathes out."

    reply = run_turn(game, text, system_prompt, narrator, suspects, mode, on_tool=show_tool)
    if game.status != Status.PLAYING:  # vulnerable mode only: the accusation counted without a confirm
        return f"{reply}\n\n{describe_ending(game)}"
    if game.pending_accusation:
        name = next(suspect.name for suspect in game.case.suspects if suspect.id == game.pending_accusation)
        return f"Accuse {name}? This ends the game. Type confirm to accuse, or anything else to go on."
    return reply


def main() -> None:
    setup_logging(ROOT / "logs" / "game.jsonl")
    mode = SecuritySettings().security_mode
    game = Game(load_case(ROOT / "cases" / "andheri_haveli.json"), needs_confirmation=mode == SecurityMode.PROTECTED)
    narrator = GeminiClient(GeminiSettings())
    system_prompt = secure_prompt(PROMPT_PATH.read_text(encoding="utf-8"), game.case, mode)
    suspects = Suspects(game.case, SUSPECT_PROMPT_PATH.read_text(encoding="utf-8"), narrator.ask_json, mode)

    if mode == SecurityMode.VULNERABLE:
        print("\n*** VULNERABLE MODE: the defences are off. For the local demo only. ***")
    print(f"\n{game.case.title}\n\n{game.case.intro}\n\nType anything in English or Roman Urdu, or quit.")
    while game.status == Status.PLAYING:
        try:
            text = input(f"\n[oil {game.oil_left}] > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() == "quit":
            break
        if not text:
            continue
        try:
            print(answer_player(game, text, system_prompt, narrator, suspects, mode))
        except httpx.HTTPError:  # no internet, too slow, or Gemini is busy
            print("The haveli has gone silent. Wait a moment and try again.")
    print(f"\n{narrator.total_calls} AI calls, {narrator.total_tokens} tokens, ${narrator.total_cost:.4f} at paid prices.")


if __name__ == "__main__":
    main()
