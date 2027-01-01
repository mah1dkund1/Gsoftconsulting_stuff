"""The suspects. Each one is a separate AI call that sees only what that person knows."""

from string import Template

from game.schemas import Case, Suspect


def as_list(lines: list[str]) -> str:
    return "\n".join(f"- {line}" for line in lines)


def build_suspect_prompt(case: Case, suspect: Suspect, template: str) -> str:
    """Fill in the prompt for one suspect.

    Every fact is passed by name, so nothing gets in by accident. Left out on purpose: the solution,
    the clues, what checking the alibi shows, and what the other suspects know.
    """
    others = [f"{other.name} ({other.role})" for other in case.suspects if other.id != suspect.id]
    return Template(template).substitute(
        name=suspect.name,
        role=suspect.role,
        personality=suspect.personality,
        speaking_style=suspect.speaking_style,
        sample_line=suspect.sample_line,
        victim=case.victim,
        others="; ".join(others),
        knows=as_list(suspect.knows),
        alibi_claim=suspect.alibi_claim,
        secret=suspect.secret,
        evasive_topics=", ".join(suspect.evasive_topics),
    )
