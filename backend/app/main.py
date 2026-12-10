from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from .api import auth, petugas, publik
from .config import Settings, load_settings
from .db import Base, make_engine, make_session_factory
from .magma_client import LiveMagmaClient, MagmaNotConfigured, MagmaRateLimited, MockMagmaClient, PollGuard
from .models import AppState
from .scheduler import jalankan_sekali, loop_berkala
from .security import PembatasGagal

log = logging.getLogger("vulkara")

CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)
UBAH = {"POST", "PUT", "PATCH", "DELETE"}


class KeamananMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method in UBAH:
            origin = request.headers.get("origin")
            host = request.headers.get("host", "")
            if not origin or urlparse(origin).netloc != host:
                return JSONResponse({"detail": "Asal permintaan tidak diizinkan"}, status_code=403)
        resp = await call_next(request)
        resp.headers["Content-Security-Policy"] = CSP
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
        if request.url.path.startswith("/api/") and "Cache-Control" not in resp.headers:
            resp.headers["Cache-Control"] = "no-store"
        return resp


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    session_factory = make_session_factory(engine)

    def get_step() -> int:
        with session_factory() as db:
            row = db.get(AppState, "mock_step")
            return int(row.value) if row else 0

    guard = PollGuard(3, settings.magma_login_min_interval_seconds)
    mock_client = MockMagmaClient(settings.mock_fixture, get_step)
    if settings.magma_mode == "mock":
        client = mock_client
    else:
        client = LiveMagmaClient(settings.magma_base_url, settings.magma_app_id, settings.magma_secret_key, guard)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        tugas = None
        if settings.auto_ingest:
            tugas = asyncio.create_task(
                loop_berkala(session_factory, client, guard, settings.app_secret_key, settings.magma_poll_interval_seconds)
            )
        try:
            yield
        finally:
            if tugas:
                tugas.cancel()

    app = FastAPI(title="VULKARA", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.pembatas = PembatasGagal()
    app.state.guard = guard
    app.state.client = client
    app.state.mock_client = mock_client
    app.add_middleware(KeamananMiddleware)
    app.include_router(publik.router)
    app.include_router(auth.router)
    app.include_router(petugas.router)
    # Statis dipasang terakhir supaya rute /api menang.
    app.mount("/", StaticFiles(directory=str(settings.web_dir), html=True), name="web")
    return app


def app_factory() -> FastAPI:  # untuk: uvicorn app.main:app_factory --factory
    return create_app()
