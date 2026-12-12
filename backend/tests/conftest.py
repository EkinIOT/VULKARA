from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.magma.simulasi import SimulatedMagmaClient

ORIGIN = "http://testserver"


def buat_settings(tmp_path: Path, **ubah) -> Settings:
    base = dict(
        env="test",
        mode_data="simulasi",
        izinkan_simulasi=True,
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        audit_hmac_key=b"kunci-uji-" + b"x" * 32,
        magma_base_url="",
        magma_app_id="",
        magma_secret_key="",
        magma_token_file=tmp_path / ".magma_token",
        poll_interval_seconds=600,
        stale_after_seconds=1800,
        public_base_url="http://testserver",
        allowed_origins=(ORIGIN,),
        cookie_secure=False,
        session_hours=12,
        start_poller=False,
    )
    base.update(ubah)
    return Settings(**base)


@pytest.fixture(autouse=True)
def tanpa_dotenv(monkeypatch):
    """Tes tidak boleh membaca .env asli (berisi kredensial MAGMA)."""
    monkeypatch.setattr("app.config._load_dotenv", lambda _path: None)


@pytest.fixture
def settings(tmp_path):
    return buat_settings(tmp_path)


@pytest.fixture
def app(settings):
    return create_app(settings, SimulatedMagmaClient())


@pytest.fixture
def client(app):
    with TestClient(app, headers={"Origin": ORIGIN}) as c:
        yield c


@pytest.fixture
def demo(app, settings):
    """Data demo: langkah simulasi 0, dua pengguna, objek contoh."""
    from app.cli import seed_demo

    seed_demo(settings)
    return {"supervisor": ("081100000001", "246810"), "petugas": ("081100000002", "135790")}


def masuk(client, akun):
    no_hp, pin = akun
    r = client.post("/api/auth/masuk", json={"no_hp": no_hp, "pin": pin})
    assert r.status_code == 200, r.text
    return r
