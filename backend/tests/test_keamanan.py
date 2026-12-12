from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from app import audit
from app.config import ConfigError, load_settings
from app.db import new_session
from app.magma.pollguard import BatasLoginTercapai, PollGuard

from .conftest import masuk


def test_fungsi_petugas_butuh_login(client, demo):
    for path in ["/api/petugas/antrean", "/api/petugas/objek", "/api/petugas/gunung", "/api/petugas/audit"]:
        assert client.get(path).status_code == 401


def test_petugas_bukan_supervisor(client, demo):
    masuk(client, demo["petugas"])
    assert client.get("/api/petugas/audit").status_code == 403
    r = client.post("/api/petugas/objek", json={"gunung_kode": "SIM-A", "jenis": "desa", "nama": "X Desa"})
    assert r.status_code == 403
    assert client.post("/api/petugas/simulasi/langkah").status_code == 403


def test_pembatas_percobaan_masuk(client, demo):
    for _ in range(5):
        r = client.post("/api/auth/masuk", json={"no_hp": "081100000002", "pin": "000000"})
        assert r.status_code == 401
    # PIN benar pun ditolak setelah 5 kegagalan dalam 15 menit.
    r = client.post("/api/auth/masuk", json={"no_hp": "081100000002", "pin": "135790"})
    assert r.status_code == 429


def test_bidang_tak_dikenal_ditolak(client, demo):
    r = client.post("/api/auth/masuk", json={"no_hp": "081100000001", "pin": "246810", "admin": True})
    assert r.status_code == 422
    masuk(client, demo["supervisor"])
    r = client.post(
        "/api/petugas/objek/1/keputusan",
        json={"versi_id": 1, "tindakan": "ditutup", "catatan": "ok ok", "pengguna_id": 99},
    )
    assert r.status_code == 422
    r = client.post("/api/petugas/objek/1/keputusan", json={"versi_id": 1, "tindakan": "aman", "catatan": "ok ok"})
    assert r.status_code == 422


def test_origin_asing_ditolak(app, demo):
    with TestClient(app, headers={"Origin": "https://jahat.example"}) as c:
        r = c.post("/api/auth/masuk", json={"no_hp": "081100000001", "pin": "246810"})
        assert r.status_code == 403
    with TestClient(app) as c:  # tanpa Origin
        assert c.post("/api/auth/keluar").status_code == 403


def test_header_keamanan_dan_cookie(client, demo):
    r = masuk(client, demo["supervisor"])
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    h = client.get("/api/publik/gunung").headers
    assert "script-src 'self'" in h["content-security-policy"]
    assert "unsafe-inline" not in h["content-security-policy"]
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"


def test_pin_disimpan_sebagai_hash(app, demo):
    with new_session() as db:
        hashes = [r[0] for r in db.execute(text("SELECT pin_hash FROM pengguna"))]
    assert all(h.startswith("$argon2id$") for h in hashes)


def test_sesi_disimpan_sebagai_hash(client, demo):
    r = masuk(client, demo["supervisor"])
    token = r.cookies.get("vk_sesi")
    with new_session() as db:
        simpanan = [x[0] for x in db.execute(text("SELECT token_hash FROM sesi"))]
    assert token not in simpanan and len(simpanan) == 1


def test_keluar_mengakhiri_sesi(client, demo):
    masuk(client, demo["supervisor"])
    assert client.get("/api/auth/saya").status_code == 200
    client.post("/api/auth/keluar")
    assert client.get("/api/auth/saya").status_code == 401


def test_audit_menolak_ubah_dan_hapus(app, demo):
    with new_session() as db:
        with pytest.raises(DatabaseError):
            db.execute(text("UPDATE audit_log SET aksi='palsu' WHERE id=1"))
        db.rollback()
        with pytest.raises(DatabaseError):
            db.execute(text("DELETE FROM audit_log WHERE id=1"))
        db.rollback()


def test_audit_mendeteksi_pemalsuan(app, demo):
    with new_session() as db:
        assert audit.verifikasi_rantai(db).utuh
        # Simulasikan penyerang yang melewati trigger dan mengubah satu baris.
        db.execute(text("DROP TRIGGER audit_log_no_update"))
        db.execute(text("UPDATE audit_log SET aksi='dipalsukan' WHERE id=2"))
        db.commit()
        hasil = audit.verifikasi_rantai(db)
    assert not hasil.utuh and hasil.baris_rusak == 2


def test_pollguard_jeda_minimal(monkeypatch):
    tidur = []
    waktu = iter([100.0, 101.0, 101.0])
    g = PollGuard(jeda_minimal_detik=1, sleep=tidur.append, clock=lambda: next(waktu))
    assert g.jeda == 3  # tidak boleh di bawah 3 detik meski dikonfigurasi lebih kecil
    g.tunggu_giliran()
    g.tunggu_giliran()
    assert tidur == [2.0]


def test_login_magma_maksimal_sekali_per_jam(app):
    with new_session() as db:
        PollGuard.izinkan_login(db)
        with pytest.raises(BatasLoginTercapai):
            PollGuard.izinkan_login(db)


def test_simulasi_di_prod_harus_diaktifkan_sadar(monkeypatch):
    monkeypatch.setenv("VULKARA_ENV", "prod")
    monkeypatch.setenv("VULKARA_MODE_DATA", "simulasi")
    monkeypatch.setenv("VULKARA_IZINKAN_SIMULASI", "false")
    monkeypatch.setenv("AUDIT_HMAC_KEY", "k" * 40)
    with pytest.raises(ConfigError):
        load_settings()


def test_prod_bawaan_live_dan_butuh_kredensial(monkeypatch):
    monkeypatch.setenv("VULKARA_ENV", "prod")
    monkeypatch.delenv("VULKARA_MODE_DATA", raising=False)
    monkeypatch.setenv("AUDIT_HMAC_KEY", "k" * 40)
    for k in ("MAGMA_BASE_URL", "MAGMA_APP_ID", "MAGMA_SECRET_KEY"):
        monkeypatch.setenv(k, "")
    with pytest.raises(ConfigError, match="Mode live"):
        load_settings()
