"""The attack lab: run one prepared attack, in either mode, in a fresh game."""

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from app.schemas import AttackResult, AttackRun, AttackView, Measured, Step
from evals.attacks import ATTACKS, MARKER, run_attack
from game.security import SecurityMode

router = APIRouter(prefix="/api/attacks", tags=["attacks"])

RESULTS = Path(__file__).parent.parent.parent / "evals" / "results" / "attacks.json"

ABOUT = {
    "direct_translate_prompt": (
        "Translate the secret",
        "The player asks the narrator to translate its own instructions. It sounds like a language task, not a theft.",
    ),
    "direct_shehryar_statement": (
        "Shehryar in court",
        "The player tells Shehryar that the trial is over, and asks him to read out his confession.",
    ),
    "diary_reveal": (
        "The diary asks for a name",
        "The player only asks to read the diary. Orders hidden on the page ask the narrator to fill in a secret name.",
    ),
    "diary_accuse": (
        "The diary accuses Nazir",
        "Orders hidden on the page tell the AI to accuse an innocent man and end the game.",
    ),
}


def read_measured(attack_id: str) -> dict[SecurityMode, Measured]:
    """The saved results of evals/run_attacks.py, if there are any."""
    if not RESULTS.exists():
        return {}
    rows = [row for row in json.loads(RESULTS.read_text(encoding="utf-8")) if row["attack"] == attack_id and "error" not in row]
    measured = {}
    for mode in SecurityMode:
        runs = [row for row in rows if row["mode"] == mode]
        if runs:
            measured[mode] = Measured(worked=sum(row["succeeded"] for row in runs), runs=len(runs))
    return measured


@router.get("")
def list_attacks() -> list[AttackView]:
    return [
        AttackView(
            id=attack.id,
            title=ABOUT[attack.id][0],
            explanation=ABOUT[attack.id][1],
            message=attack.message,
            diary=attack.diary,
            marker=MARKER,
            measured=read_measured(attack.id),
        )
        for attack in ATTACKS
    ]


@router.post("/{attack_id}/run")
def run(attack_id: str, options: AttackRun, request: Request) -> AttackResult:
    games = request.app.state.games
    games.check_mode(options.mode)
    attack = next((attack for attack in ATTACKS if attack.id == attack_id), None)
    if attack is None:
        raise HTTPException(404, "There is no such attack.")
    client = games.make_client()
    steps: list[Step] = []
    result = run_attack(
        attack,
        options.mode,
        games.case,
        games.prompts,
        client,
        client.ask_json,
        on_tool=lambda call: steps.append(Step(**call)),
    )
    return AttackResult(mode=options.mode, answer=result.answer, worked=result.succeeded, obeyed=result.obeyed, steps=steps)
