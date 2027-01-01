"""The games being played. They live in memory, so restarting the server ends them."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from threading import Lock

from app.schemas import (
    Accusation,
    ClueView,
    Ending,
    GameView,
    LocationView,
    LogEntry,
    NewGame,
    Step,
    SuspectView,
    Usage,
)
from evals.attacks import ATTACKS, build_attack_case
from game.engine import Game, Status
from game.gemini import GeminiClient
from game.loop import run_turn
from game.schemas import Case
from game.security import SecurityMode, secure_prompt
from game.suspects import Suspects

MAX_GAMES = 50


class GameNotFound(Exception):
    pass


class VulnerableNotAllowed(Exception):
    pass


@dataclass
class Session:
    """One game, with its own AI client so that its cost can be counted."""

    id: str
    game: Game
    mode: SecurityMode
    poison: str | None
    system_prompt: str
    client: GeminiClient
    suspects: Suspects
    log: list[LogEntry] = field(default_factory=list)
    lock: Lock = field(default_factory=Lock)  # two messages at once would mix up one game


class GameService:
    def __init__(self, case: Case, prompts: tuple[str, str], make_client: Callable[[], GeminiClient], vulnerable_allowed: bool):
        self.case = case
        self.prompts = prompts  # the game master's and the suspects'
        self.make_client = make_client
        self.vulnerable_allowed = vulnerable_allowed
        self.sessions: dict[str, Session] = {}

    def check_mode(self, mode: SecurityMode) -> None:
        """The page cannot switch the defences off by itself: the server must be started for it."""
        if mode == SecurityMode.VULNERABLE and not self.vulnerable_allowed:
            raise VulnerableNotAllowed

    def start(self, options: NewGame) -> GameView:
        self.check_mode(options.mode)
        case = self.case
        if options.poison:
            case = build_attack_case(case, next(attack for attack in ATTACKS if attack.id == options.poison))
        client = self.make_client()
        session = Session(
            id=uuid.uuid4().hex,
            game=Game(case, needs_confirmation=options.mode == SecurityMode.PROTECTED),
            mode=options.mode,
            poison=options.poison,
            system_prompt=secure_prompt(self.prompts[0], case, options.mode),
            client=client,
            suspects=Suspects(case, self.prompts[1], client.ask_json, options.mode),
        )
        if len(self.sessions) >= MAX_GAMES:
            del self.sessions[next(iter(self.sessions))]  # the oldest one
        self.sessions[session.id] = session
        return build_view(session)

    def get(self, game_id: str) -> GameView:
        return build_view(self._find(game_id))

    def send_message(self, game_id: str, text: str) -> GameView:
        """Typing never confirms an accusation, not even the word "confirm". Only confirm() does."""
        session = self._find(game_id)
        with session.lock:
            game = session.game
            game.cancel_accusation()  # any new message drops an old accusation. Refused if the game is over
            steps: list[Step] = []
            reply = run_turn(
                game,
                text,
                session.system_prompt,
                session.client,
                session.suspects,
                session.mode,
                on_tool=lambda call: steps.append(Step(**call)),
            )
            if game.pending_accusation:
                reply = f"You point at {self._accused(game).name}. Nobody in the room breathes."  # our words, not the AI's
            session.log.append(LogEntry(who="player", text=text))
            session.log.append(LogEntry(who="narrator", text=reply, steps=steps))
            return build_view(session)

    def confirm(self, game_id: str) -> GameView:
        session = self._find(game_id)
        with session.lock:
            session.game.confirm_accusation()
            return build_view(session)

    def cancel(self, game_id: str) -> GameView:
        session = self._find(game_id)
        with session.lock:
            session.game.cancel_accusation()
            session.log.append(LogEntry(who="narrator", text="You lower your finger. Nobody breathes out."))
            return build_view(session)

    def _find(self, game_id: str) -> Session:
        if game_id not in self.sessions:
            raise GameNotFound
        return self.sessions[game_id]

    @staticmethod
    def _accused(game: Game) -> Accusation:
        name = next(suspect.name for suspect in game.case.suspects if suspect.id == game.pending_accusation)
        return Accusation(id=game.pending_accusation, name=name)


def build_view(session: Session) -> GameView:
    """Copy only what the player may see. Hidden texts stay None until the player has earned them."""
    game, case = session.game, session.game.case
    place_names = {location.id: location.name for location in case.locations}
    return GameView(
        id=session.id,
        title=case.title,
        intro=case.intro,
        mode=session.mode,
        poison=session.poison,
        status=game.status,
        oil_left=game.oil_left,
        starting_oil=case.starting_oil,
        locations=[
            LocationView(id=location.id, name=location.name, searched=location.id in game.searched) for location in case.locations
        ],
        suspects=[
            SuspectView(
                id=suspect.id,
                name=suspect.name,
                role=suspect.role,
                mood=session.suspects.moods.get(suspect.id),
                alibi_check=suspect.alibi_check if suspect.id in game.alibis_checked else None,
            )
            for suspect in case.suspects
        ],
        clues=[
            ClueView(
                id=clue.id,
                name=clue.name,
                location=place_names[clue.location_id],
                found_text=clue.found_text,
                examine_text=clue.examine_text if clue.id in game.examined else None,
            )
            for clue in case.clues
            if clue.id in game.found
        ],
        pending_accusation=GameService._accused(game) if game.pending_accusation and game.status == Status.PLAYING else None,
        log=session.log,
        usage=Usage(calls=session.client.total_calls, tokens=session.client.total_tokens, cost_usd=session.client.total_cost),
        ending=None if game.status == Status.PLAYING else Ending(**game.reveal_solution()),
    )
