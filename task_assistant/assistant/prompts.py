"""System prompts live in prompts/<version>.txt, one file per version, so each change has a history."""

from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"
DEFAULT_PROMPT = "v0"


def load_prompt(version: str) -> str:
    """The text of one prompt version. An empty file means no system message."""
    path = PROMPTS_DIR / f"{version}.txt"
    if not path.is_file():
        available = ", ".join(sorted(p.stem for p in PROMPTS_DIR.glob("*.txt"))) or "none"
        raise FileNotFoundError(f"there is no prompt {version!r}. Available: {available}")
    return path.read_text(encoding="utf-8").strip()
