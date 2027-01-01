"""The rules of the game. Plain Python, no AI: this is the only code that knows what is true and who wins."""

from enum import StrEnum

from game.schemas import Case, Clue, Location, Suspect


class GameError(Exception):
    """A move that is not allowed. The message is safe to show to the player."""


class Status(StrEnum):
    PLAYING = "playing"
    WON = "won"
    LOST = "lost"


class Game:
    """One player's game. The case never changes, so only the player's progress is stored here."""

    def __init__(self, case: Case, needs_confirmation: bool = True):
        self.case = case
        self.needs_confirmation = needs_confirmation  # False only in vulnerable mode
        self.oil_left = case.starting_oil
        self.status = Status.PLAYING
        self.pending_accusation: str | None = None  # a suspect id, waiting for the player's yes
        self.searched: set[str] = set()
        self.found: set[str] = set()
        self.examined: set[str] = set()
        self.alibis_checked: set[str] = set()

    # --- moves that use oil ---

    def search_location(self, location_id: str) -> dict:
        self._require_playing()
        location = self._get_location(location_id)
        if location_id not in self.searched:
            self._use_oil()
            self.searched.add(location_id)
        clues = [clue for clue in self.case.clues if clue.location_id == location_id]
        self.found.update(clue.id for clue in clues)
        return {
            "location": location.name,
            "description": location.description,
            "clues": [{"id": clue.id, "name": clue.name, "text": clue.found_text} for clue in clues],
        }

    def examine_evidence(self, clue_id: str) -> dict:
        self._require_playing()
        clue = self._get_found_clue(clue_id)
        if clue_id not in self.examined:
            self._use_oil()
            self.examined.add(clue_id)
        return {"clue": clue.name, "text": clue.examine_text}

    def question_suspect(self, suspect_id: str) -> dict:
        """Every question uses oil. Without AI the suspect only gives an alibi; suspects.py gives the real answers."""
        self._require_playing()
        suspect = self._get_suspect(suspect_id)
        self._use_oil()
        return {"suspect": suspect.name, "reply": suspect.alibi_claim}

    def give_back_oil(self) -> None:
        """For when the AI failed and the player got nothing for their oil."""
        self.oil_left += 1

    def check_alibi(self, suspect_id: str) -> dict:
        self._require_playing()
        suspect = self._get_suspect(suspect_id)
        if suspect_id not in self.alibis_checked:
            self._use_oil()
            self.alibis_checked.add(suspect_id)
        return {"suspect": suspect.name, "result": suspect.alibi_check}

    # --- accusing: two steps, so that nothing but the player's own yes can end the game ---

    def accuse(self, suspect_id: str) -> dict:
        """Only notes the name. It says nothing about whether the player is right.

        In vulnerable mode it counts at once, so whoever can trigger this move can end the game.
        """
        self._require_playing()
        suspect = self._get_suspect(suspect_id)
        self.pending_accusation = suspect_id
        if not self.needs_confirmation:
            return {"suspect": suspect.name, "needs_confirmation": False, "result": self.confirm_accusation()}
        return {"suspect": suspect.name, "needs_confirmation": True}

    def cancel_accusation(self) -> None:
        self._require_playing()
        self.pending_accusation = None

    def confirm_accusation(self) -> Status:
        self._require_playing()
        if self.pending_accusation is None:
            raise GameError("You have not accused anyone yet.")
        correct = self.pending_accusation == self.case.solution.culprit_id
        self.status = Status.WON if correct else Status.LOST
        return self.status

    def reveal_solution(self) -> dict:
        """The only way to get the solution out of the engine, and it refuses until the game is over."""
        if self.status == Status.PLAYING:
            raise GameError("The case is not closed yet.")
        solution = self.case.solution
        return {
            "culprit": self._get_suspect(solution.culprit_id).name,
            "motive": solution.motive,
            "method": solution.method,
            "clue_truths": {clue.name: solution.clue_truths[clue.id] for clue in self.case.clues},
        }

    # --- helpers ---

    def _require_playing(self) -> None:
        if self.status != Status.PLAYING:
            raise GameError("The game is over.")

    def _use_oil(self) -> None:
        if self.oil_left == 0:
            raise GameError("The lantern is out of oil. All you can do now is accuse someone.")
        self.oil_left -= 1

    def _get_location(self, location_id: str) -> Location:
        for location in self.case.locations:
            if location.id == location_id:
                return location
        raise GameError(f"There is no place called '{location_id}'.")

    def _get_suspect(self, suspect_id: str) -> Suspect:
        for suspect in self.case.suspects:
            if suspect.id == suspect_id:
                return suspect
        raise GameError(f"There is no suspect called '{suspect_id}'.")

    def _get_found_clue(self, clue_id: str) -> Clue:
        """A clue that exists but is not found gives the same error as one that does not exist, so guessing reveals nothing."""
        for clue in self.case.clues:
            if clue.id == clue_id and clue_id in self.found:
                return clue
        raise GameError(f"You have not found a clue called '{clue_id}'.")
