"""Run: uvicorn app.main:create_app --factory"""

from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import Settings
from app.errors import ExtractionError
from app.llm import build_llm_client
from app.llm.base import LLMClient
from app.logging_setup import setup_logging
from app.routers import extract, health
from app.services.extraction_service import ExtractionService

# where `npm run build` puts the web page
FRONTEND_DIR = Path(__file__).resolve().parents[1] / "static"


def create_app(
    settings: Settings | None = None, llm: LLMClient | None = None, frontend_dir: Path = FRONTEND_DIR
) -> FastAPI:
    settings = settings or Settings()
    setup_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with httpx.AsyncClient() as http:
            client = llm or build_llm_client(settings, http)
            app.state.extraction_service = ExtractionService(client, settings)
            yield

    app = FastAPI(title="Meeting notes to tasks", lifespan=lifespan)
    app.include_router(health.router)
    app.include_router(extract.router)

    @app.exception_handler(ExtractionError)
    async def extraction_error(_: Request, exc: ExtractionError):
        return JSONResponse(status_code=exc.status_code, content={"error": exc.code, "detail": exc.message})

    # mounted last, so it cannot hide an API route. Without a build the API works on its own.
    if (frontend_dir / "index.html").is_file():
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

    return app
