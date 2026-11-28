"""FastAPI application entry point."""
from __future__ import annotations

import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response

from ..repository import Repository
from .routes import (
    analysis_router,
    backtest_router,
    equities_router,
    pipeline_router,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"

# Local research UI: always revalidate so edits to analysis.js / CSS show up
# without a hard browser refresh fighting a cached copy.
_NO_CACHE = "no-store, no-cache, must-revalidate, max-age=0"
_ASSET_REF = re.compile(r'((?:href|src)=")(/static/)([^"?]+)(\?[^"]*)?(")')


@asynccontextmanager
async def _lifespan(app: FastAPI):
    # Ensure the schema exists. It is idempotent and every write is an
    # upsert, so restarting the app never clobbers data.
    Repository().init()
    yield


def _asset_version(name: str) -> str:
    path = STATIC_DIR / name
    try:
        return str(int(path.stat().st_mtime))
    except OSError:
        return "0"


def _html_page(filename: str) -> HTMLResponse:
    """Serve an HTML file with mtime cache-busters on `/static/…` refs."""
    raw = (STATIC_DIR / filename).read_text(encoding="utf-8")

    def _bust(match: re.Match) -> str:
        asset = match.group(3)
        return f'{match.group(1)}{match.group(2)}{asset}?v={_asset_version(asset)}{match.group(5)}'

    body = _ASSET_REF.sub(_bust, raw)
    return HTMLResponse(
        body,
        headers={
            "Cache-Control": _NO_CACHE,
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


def create_app() -> FastAPI:
    app = FastAPI(
        title="Financial Sentiment Pipeline",
        description="Fetch, score, and analyze financial news sentiment.",
        version="0.1.0",
        lifespan=_lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def disable_static_cache(request: Request, call_next) -> Response:
        response = await call_next(request)
        path = request.url.path
        if path.startswith("/static/") or path.endswith(".html") or path == "/":
            response.headers["Cache-Control"] = _NO_CACHE
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    app.include_router(equities_router)
    app.include_router(pipeline_router)
    app.include_router(analysis_router)
    app.include_router(backtest_router)

    if STATIC_DIR.is_dir():
        # Register HTML routes BEFORE the /static mount so they cannot be
        # shadowed by mount ordering quirks in Starlette/FastAPI.
        @app.get("/")
        def index() -> HTMLResponse:
            return _html_page("index.html")

        @app.get("/analysis.html")
        def analysis_page() -> HTMLResponse:
            return _html_page("analysis.html")

        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    return app


app = create_app()
