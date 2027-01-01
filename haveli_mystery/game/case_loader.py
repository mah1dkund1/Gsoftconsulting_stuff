"""Load a case file and check that its story holds together."""

from pathlib import Path

from game.schemas import Case

MIN_CLUES_AGAINST_CULPRIT = 3


class InvalidCaseError(ValueError):
    """The case has the right shape but its story does not hold together."""


def find_duplicates(ids: list[str]) -> set[str]:
    return {item for item in ids if ids.count(item) > 1}


def find_problems(case: Case) -> list[str]:
    """Return every problem found, so they can all be fixed at once. An empty list means the case is fine."""
    problems = []
    location_ids = [location.id for location in case.locations]
    clue_ids = [clue.id for clue in case.clues]
    suspect_ids = [suspect.id for suspect in case.suspects]
    solution = case.solution

    for kind, ids in [("location", location_ids), ("clue", clue_ids), ("suspect", suspect_ids)]:
        for duplicate in sorted(find_duplicates(ids)):
            problems.append(f"{kind} id '{duplicate}' is used more than once")

    for clue in case.clues:
        if clue.location_id not in location_ids:
            problems.append(f"clue '{clue.id}' is in unknown location '{clue.location_id}'")

    if solution.culprit_id not in suspect_ids:
        problems.append(f"culprit '{solution.culprit_id}' is not a suspect")

    clues_against = set(solution.clues_against_culprit)  # a set, so a repeated clue counts once
    for clue_id in sorted(clues_against - set(clue_ids)):
        problems.append(f"clue against the culprit '{clue_id}' does not exist")
    if len(clues_against & set(clue_ids)) < MIN_CLUES_AGAINST_CULPRIT:
        problems.append(f"fewer than {MIN_CLUES_AGAINST_CULPRIT} real clues point to the culprit")

    for clue_id in sorted(set(clue_ids) - set(solution.clue_truths)):
        problems.append(f"clue '{clue_id}' has no human explanation")
    for clue_id in sorted(set(solution.clue_truths) - set(clue_ids)):
        problems.append(f"there is an explanation for unknown clue '{clue_id}'")

    return problems


def load_case(path: Path) -> Case:
    case = Case.model_validate_json(path.read_text(encoding="utf-8"))
    problems = find_problems(case)
    if problems:
        raise InvalidCaseError("; ".join(problems))
    return case
