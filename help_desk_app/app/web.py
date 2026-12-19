"""Serves the built React app (frontend/dist) under /app, next to the API.

The UI has its own prefix so its page URLs (/app/tickets/5) never collide with API routes (/tickets/5).
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

# the Dockerfile copies the build here; on the host the folder usually doesn't exist
DEFAULT_FRONTEND_DIR = Path(__file__).resolve().parents[1] / "static"


def mount_frontend(app: FastAPI, directory: Path) -> None:
    """No-op when there is no build, so the API runs fine without the front end."""
    index = directory / "index.html"
    if not index.is_file():
        return

    app.mount("/app/assets", StaticFiles(directory=directory / "assets"), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    @app.get("/app", include_in_schema=False)
    async def to_frontend() -> RedirectResponse:
        return RedirectResponse("/app/")

    # every other /app/... URL is a page the browser-side router handles, so it gets index.html.
    # The requested path is never used to open a file.
    @app.get("/app/{page:path}", include_in_schema=False)
    async def spa(page: str) -> FileResponse:
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
