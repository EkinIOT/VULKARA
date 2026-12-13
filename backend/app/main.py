"""Aplikasi FastAPI satu proses: API, penarik data terjadwal, dan berkas statis web/."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import audit
from .config import WEB_DIR, Settings, load_settings
from .db import create_all, init_engine
from .magma.client import MagmaClient
from .magma.ingest import Penjadwal
from .magma.pollguard import PollGuard
from .runtime import Runtime, set_runtime
from .security import CekOrigin, HeaderKeamanan

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def buat_client(s: Settings) -> MagmaClient:
    if s.simulasi:
        from .magma.simulasi import SimulatedMagmaClient

        return SimulatedMagmaClient()
    from .magma.live import LiveMagmaClient

    return LiveMagmaClient(s, PollGuard(jeda_minimal_detik=3))


def create_app(settings: Settings | None = None, client: MagmaClient | None = None) -> FastAPI:
    s = settings or load_settings()
    init_engine(s.database_url)
    create_all()
    audit.set_key(s.audit_hmac_key)
    c = client or buat_client(s)
    set_runtime(Runtime(settings=s, client=c))

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        penjadwal = None
        if s.start_poller:
            penjadwal = Penjadwal(c, s.poll_interval_seconds)
            penjadwal.mulai()
        yield
        if penjadwal:
            await penjadwal.berhenti()

    app = FastAPI(
        title="VULKARA",
        version="0.1.0",
        lifespan=lifespan,
        # Dokumentasi OpenAPI hanya di mode pengembangan.
        docs_url="/api/docs" if s.is_dev else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if s.is_dev else None,
    )

    @app.exception_handler(RequestValidationError)
    async def _validasi(_req: Request, exc: RequestValidationError):
        pesan = "; ".join(
            f"{'.'.join(str(x) for x in e['loc'][1:]) or 'body'}: {e['msg']}" for e in exc.errors()
        )
        return JSONResponse({"detail": f"Masukan tidak valid: {pesan}"[:500]}, status_code=422)

    from .routers import auth, lahar, petugas, publik

    app.include_router(publik.router)
    app.include_router(auth.router)
    app.include_router(petugas.router)
    app.include_router(lahar.router)

    @app.get("/api/sehat")
    def sehat():
        return {"ok": True, "mode_data": s.mode_data}

    app.add_middleware(CekOrigin, allowed=s.allowed_origins)
    app.add_middleware(HeaderKeamanan, hsts=s.public_base_url.startswith("https://"))

    if WEB_DIR.is_dir():
        app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app


def app_factory() -> FastAPI:
    """Untuk `uvicorn app.main:app_factory --factory`."""
    return create_app()
