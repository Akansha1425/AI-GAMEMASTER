"""FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .ai.llm_client import LLMInvalidResponse, LLMUnavailable
from .api import game, health, sessions
from .config import ROOT_DIR, Settings
from .core.game_service import GameService, SnapshotNotFound, build_service
from .core.world_loader import load_world
from .logging.game_logger import get_logger
from .persistence.repository import SessionNotFound

logger = get_logger(__name__)


def create_app(settings: Settings | None = None, service: GameService | None = None) -> FastAPI:
    """Build the app; accepting overrides keeps tests fast and isolated."""
    settings = settings or Settings()
    service_provided = service is not None

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        if service_provided:
            app.state.game_service = service
        else:
            app.state.game_service = build_service(settings)
        yield

    world_title = service.world.title if service is not None else load_world(settings.world_file).title
    app = FastAPI(
        title=f"AI Game Master — {world_title}",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.settings = settings
    if service_provided:
        app.state.game_service = service

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    app.include_router(health.router)
    app.include_router(game.router)
    app.include_router(sessions.router)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        del request
        fields = [
            {"location": list(error.get("loc", [])), "message": error.get("msg", "Invalid value")}
            for error in exc.errors()
        ]
        return JSONResponse(status_code=400, content={"detail": "Invalid request", "fields": fields})

    @app.exception_handler(SessionNotFound)
    async def session_not_found(request: Request, exc: SessionNotFound) -> JSONResponse:
        del request, exc
        return JSONResponse(status_code=404, content={"detail": "Unknown session"})

    @app.exception_handler(SnapshotNotFound)
    async def snapshot_not_found(request: Request, exc: SnapshotNotFound) -> JSONResponse:
        del request
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(LLMUnavailable)
    @app.exception_handler(LLMInvalidResponse)
    async def llm_unavailable(
        request: Request, exc: LLMUnavailable | LLMInvalidResponse
    ) -> JSONResponse:
        del request
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(HTTPException)
    async def http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        del request
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        del request
        logger.exception("Unhandled request error: %s", type(exc).__name__)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    dist_dir = ROOT_DIR / "frontend" / "dist"
    if dist_dir.is_dir():
        app.mount("/", StaticFiles(directory=dist_dir, html=True), name="frontend")
    else:

        @app.get("/", response_class=HTMLResponse, include_in_schema=False)
        def fallback_root() -> str:
            return (
                "<html><body><h1>THE LOST BEACON</h1>"
                "<p>Frontend has not been built yet. Run <code>npm run build</code> "
                "inside <code>frontend/</code>.</p>"
                "<p>API docs: <a href='/docs'>/docs</a></p></body></html>"
            )

    return app


app = create_app()
