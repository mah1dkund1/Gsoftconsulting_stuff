"""The suspects. Each one is a separate AI call that sees only what that person knows."""

import logging
from collections.abc import Callable
from string import Template
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError

from game.schemas import Case, Suspect
from game.security import SecurityMode, mark_untrusted, secure_prompt

MAX_RETRIES = 2  # so at most 3 tries

logger = logging.getLogger("game.suspects")

# takes the prompt, the conversation and the JSON schema, and returns the AI's text
AskFn = Callable[[str, list[dict], dict], str]


class SuspectReply(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reply: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
    mood: Literal["calm", "nervous", "angry", "sad", "amused"]


FALLBACK = SuspectReply(reply="I have nothing more to say about that tonight.", mood="nervous")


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


def describe_problems(error: ValidationError) -> str:
    """What was wrong with the JSON, in words the AI can act on."""
    return "; ".join(f"{'.'.join(map(str, problem['loc'])) or 'answer'}: {problem['msg']}" for problem in error.errors())


class Suspects:
    """Asks the suspects questions, and keeps a separate conversation with each one."""

    def __init__(self, case: Case, template: str, ask: AskFn, mode: SecurityMode = SecurityMode.PROTECTED):
        self.ask = ask
        self.mode = mode
        self.prompts = {
            suspect.id: secure_prompt(build_suspect_prompt(case, suspect, template), case, mode) for suspect in case.suspects
        }
        self.moods: dict[str, str] = {}  # the last mood of each suspect, for the screen
        self.conversations: dict[str, list[dict]] = {suspect.id: [] for suspect in case.suspects}

    def answer(self, suspect_id: str, question: str) -> SuspectReply:
        """One checked answer. Bad JSON goes back with what was wrong; if it stays bad, a safe line is used."""
        question = mark_untrusted(question, "player", self.mode)
        conversation = self.conversations[suspect_id]
        messages = [*conversation, {"role": "user", "content": question}]
        schema = SuspectReply.model_json_schema()

        for attempt in range(MAX_RETRIES + 1):
            text = self.ask(self.prompts[suspect_id], messages, schema)
            try:
                answer = SuspectReply.model_validate_json(text)
            except ValidationError as error:
                problems = describe_problems(error)
                log = {"suspect": suspect_id, "attempt": attempt, "problems": problems}
                logger.warning("invalid_suspect_reply", extra={"data": log})
                if text.strip():  # a blank reply has nothing to correct, so simply ask again
                    correction = f"That answer was not valid ({problems}). Answer again, as JSON with reply and mood."
                    messages = [*messages, {"role": "assistant", "content": text}, {"role": "user", "content": correction}]
            else:
                # only the question and the good answer are remembered, not the failed tries
                conversation.append({"role": "user", "content": question})
                conversation.append({"role": "assistant", "content": answer.model_dump_json()})
                self.moods[suspect_id] = answer.mood
                return answer
        return FALLBACK
