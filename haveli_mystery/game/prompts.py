"""Which prompt versions the game uses. One place, so the page, the terminal and the attack script always agree."""

from pathlib import Path

PROMPTS = Path(__file__).parent.parent / "prompts"
GAME_MASTER = PROMPTS / "game_master" / "v4.txt"  # the best of the four: see evals/results/messages.md
SUSPECT = PROMPTS / "suspect" / "v1.txt"


def load_prompts() -> tuple[str, str]:
    """The game master's prompt and the suspects' prompt."""
    return GAME_MASTER.read_text(encoding="utf-8"), SUSPECT.read_text(encoding="utf-8")
