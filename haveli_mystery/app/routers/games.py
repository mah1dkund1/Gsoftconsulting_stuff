"""Playing the game. Each address does one thing and hands the work to the service."""

from fastapi import APIRouter, Request

from app.game_service import GameService
from app.schemas import GameView, NewGame, PlayerMessage, Setup

router = APIRouter(prefix="/api", tags=["game"])


def service(request: Request) -> GameService:
    return request.app.state.games


@router.get("/setup")
def read_setup(request: Request) -> Setup:
    games = service(request)
    return Setup(title=games.case.title, intro=games.case.intro, vulnerable_allowed=games.vulnerable_allowed)


@router.post("/games", status_code=201)
def start_game(options: NewGame, request: Request) -> GameView:
    return service(request).start(options)


@router.get("/games/{game_id}")
def read_game(game_id: str, request: Request) -> GameView:
    return service(request).get(game_id)


@router.post("/games/{game_id}/messages")
def send_message(game_id: str, message: PlayerMessage, request: Request) -> GameView:
    return service(request).send_message(game_id, message.text)


@router.post("/games/{game_id}/accusation/confirm")
def confirm_accusation(game_id: str, request: Request) -> GameView:
    return service(request).confirm(game_id)


@router.post("/games/{game_id}/accusation/cancel")
def cancel_accusation(game_id: str, request: Request) -> GameView:
    return service(request).cancel(game_id)
