"""Puts the web app together: the service, the addresses, the errors and the page."""

from collections.abc import Callable
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.game_service import GameNotFound, GameService, VulnerableNotAllowed
from app.routers import attacks, games
from game.case_loader import load_case
from game.engine import GameError
from game.gemini import GeminiClient, GeminiSettings, is_daily_limit
from game.logging_setup import setup_logging
from game.prompts import load_prompts
from game.security import SecurityMode, SecuritySettings

ROOT = Path(__file__).parent.parent


def describe_ai_failure(error: httpx.HTTPError) -> str:
    if is_daily_limit(error):
        return "Gemini's free limit for today is used up for this model. Set GEMINI_MODEL to another model, or play tomorrow."
    if isinstance(error, httpx.HTTPStatusError) and error.response.status_code == 429:
        return "Gemini's free limit is used up for now. Wait a minute, then send it again."
    if isinstance(error, httpx.HTTPStatusError) and error.response.status_code < 500:
        return "Gemini refused the request. Check the key and the model name in the .env file."
    return "The haveli has gone silent: Gemini did not answer. Check the internet and send it again."


def create_app(security: SecuritySettings | None = None, make_client: Callable[[], GeminiClient] | None = None) -> FastAPI:
    """Tests pass their own settings and a fake AI. Otherwise both come from the .env file."""
    security = security or SecuritySettings()
    if make_client is None:
        setup_logging(ROOT / "logs" / "game.jsonl")  # only for real games, so tests do not write to the log
        settings = GeminiSettings()
        http = httpx.Client(timeout=20)  # shared, so connections are reused

        def make_client() -> GeminiClient:
            return GeminiClient(settings, http)

    app = FastAPI(title="Andheri Haveli")
    app.state.games = GameService(
        load_case(ROOT / "cases" / "andheri_haveli.json"),
        load_prompts(),
        make_client,
        vulnerable_allowed=security.security_mode == SecurityMode.VULNERABLE,
    )

    def answer(status: int, text: str) -> JSONResponse:
        return JSONResponse({"detail": text}, status_code=status)

    @app.exception_handler(GameError)
    def on_game_error(request: Request, error: GameError) -> JSONResponse:
        return answer(409, str(error))

    @app.exception_handler(GameNotFound)
    def on_not_found(request: Request, error: GameNotFound) -> JSONResponse:
        return answer(404, "That game is gone. Start a new one.")

    @app.exception_handler(VulnerableNotAllowed)
    def on_not_allowed(request: Request, error: VulnerableNotAllowed) -> JSONResponse:
        return answer(403, "Vulnerable mode is locked. Start the server with SECURITY_MODE=vulnerable.")

    @app.exception_handler(httpx.HTTPError)
    def on_ai_failure(request: Request, error: httpx.HTTPError) -> JSONResponse:
        return answer(503, describe_ai_failure(error))

    app.include_router(games.router)
    app.include_router(attacks.router)
    app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
    return app
