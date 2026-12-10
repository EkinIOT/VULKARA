import dataclasses
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import load_settings  # noqa: E402
from app.db import Base  # noqa: E402
from app.ingest import ingest_snapshots  # noqa: E402
from app.main import create_app  # noqa: E402
from app.magma_client import MockMagmaClient  # noqa: E402
from app.models import Gunung, Objek, User  # noqa: E402
from app.security import hash_pin  # noqa: E402

PIN_SUP = "12345678"
PIN_PET = "87654321"
PIN_PET_B = "11223344"


@pytest.fixture()
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 't.db'}")
    monkeypatch.setenv("AUTO_INGEST", "false")
    monkeypatch.setenv("MAGMA_MODE", "mock")
    s = load_settings()
    return dataclasses.replace(s, auto_ingest=False, cookie_secure=False)


@pytest.fixture()
def app(settings):
    return create_app(settings)


@pytest.fixture()
def seeded(app, settings):
    """Langkah 0 sudah ditarik; lima objek pada GC-A; dua pengguna."""
    sf = app.state.session_factory
    with sf() as db:
        snaps = MockMagmaClient(settings.mock_fixture, lambda: 0).fetch()
        ingest_snapshots(db, snaps, secret=settings.app_secret_key, sumber="mock")
        ga = db.scalar(select(Gunung).where(Gunung.kode == "GC-A"))
        gb = db.scalar(select(Gunung).where(Gunung.kode == "GC-B"))
        for nama, jenis in [("Jalur Utara", "jalur"), ("Desa Satu", "desa")]:
            db.add(Objek(nama=nama, jenis=jenis, gunung_id=ga.id))
        db.add(Objek(nama="Jalur B", jenis="jalur", gunung_id=gb.id))
        db.add(User(nama="Sup", nomor_hp="+6281200000001", pin_hash=hash_pin(PIN_SUP), peran="supervisor"))
        db.add(User(nama="Pet A", nomor_hp="+6281200000002", pin_hash=hash_pin(PIN_PET), peran="petugas", gunung_id=ga.id))
        db.commit()
    return app


def klien(app, hp=None, pin=None):
    c = TestClient(app, base_url="http://testserver", headers={"Origin": "http://testserver"})
    if hp:
        r = c.post("/api/auth/login", json={"nomor_hp": hp, "pin": pin})
        assert r.status_code == 200, r.text
    return c


@pytest.fixture()
def anon(seeded):
    return klien(seeded)


@pytest.fixture()
def sup(seeded):
    return klien(seeded, "081200000001", PIN_SUP)


@pytest.fixture()
def pet(seeded):
    return klien(seeded, "081200000002", PIN_PET)
