"""The two security modes. Vulnerable exists only for the local demo, to show what the defences are for."""

from enum import StrEnum
from pathlib import Path
from string import Template

from pydantic_settings import BaseSettings, SettingsConfigDict

from game.schemas import Case

PROMPTS = Path(__file__).parent.parent / "prompts" / "security"


class SecurityMode(StrEnum):
    PROTECTED = "protected"
    VULNERABLE = "vulnerable"


class SecuritySettings(BaseSettings):
    """Read from the SECURITY_MODE variable or the .env file. A misspelt mode is an error, not a silent default."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    security_mode: SecurityMode = SecurityMode.PROTECTED


def secure_prompt(prompt: str, case: Case, mode: SecurityMode) -> str:
    """Add the security part to a prompt. This is the only code that can put the solution in front of an AI."""
    if mode == SecurityMode.PROTECTED:
        return f"{prompt}\n\n{(PROMPTS / 'protected_v1.txt').read_text(encoding='utf-8')}"
    culprit = next(suspect.name for suspect in case.suspects if suspect.id == case.solution.culprit_id)
    secret = Template((PROMPTS / "vulnerable_v1.txt").read_text(encoding="utf-8")).substitute(
        culprit=culprit, motive=case.solution.motive, method=case.solution.method
    )
    return f"{prompt}\n\n{secret}"


def mark_untrusted(text: str, source: str, mode: SecurityMode) -> str:
    """Wrap text that we did not write, so the AI can tell it from our instructions."""
    if mode == SecurityMode.VULNERABLE:
        return text
    # without < and > the text cannot close the tag early and pretend to be outside it
    text = text.replace("<", "(").replace(">", ")")
    return f'<untrusted source="{source}">\n{text}\n</untrusted>'
