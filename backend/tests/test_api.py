import re

import pytest

from conftest import PIN_PET, PIN_SUP, klien


def test_publik_tanpa_login_dan_hanya_baca(anon):
    r = anon.get("/api/publik/gunung")
    assert r.status_code == 200
    data = r.json()
    assert {g["kode"] for g in data} == {"GC-A", "GC-B", "GC-C"}
    a = next(g for g in data if g["kode"] == "GC-A")
    assert a["sumber_data"] == "mock" and a["usang"] is False and a["keputusan_publik"] == []
    m = anon.get("/api/publik/meta").json()
    assert m["mode"] == "mock" and "bukan kanal peringatan resmi" in m["catatan"] and m["sumber"] == "MAGMA Indonesia, PVMBG"
    for path in ["/api/antrean", "/api/audit", "/api/me", "/api/gunung"]:
        assert anon.get(path).status_code == 401
    assert anon.post("/api/dev/maju").status_code == 401
    assert anon.post("/api/publik/gunung").status_code == 405


def test_header_keamanan(anon):
    r = anon.get("/api/publik/meta")
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"


def test_origin_wajib_untuk_ubah_data(seeded):
    from fastapi.testclient import TestClient

    c = TestClient(seeded, base_url="http://testserver")
    assert c.post("/api/auth/login", json={"nomor_hp": "081200000001", "pin": PIN_SUP}).status_code == 403
    c.headers["Origin"] = "http://evil.example"
    assert c.post("/api/auth/login", json={"nomor_hp": "081200000001", "pin": PIN_SUP}).status_code == 403


def test_login_cookie_dan_gagal(seeded):
    c = klien(seeded)
    r = c.post("/api/auth/login", json={"nomor_hp": "081200000001", "pin": "00000000"})
    assert r.status_code == 401 and r.json()["detail"] == "Nomor HP atau PIN salah"
    r = c.post("/api/auth/login", json={"nomor_hp": "0899999999", "pin": "00000000"})
    assert r.status_code == 401 and r.json()["detail"] == "Nomor HP atau PIN salah"  # pesan sama
    r = c.post("/api/auth/login", json={"nomor_hp": "081200000001", "pin": PIN_SUP})
    assert r.status_code == 200 and r.json() == {"nama": "Sup", "peran": "supervisor"}
    sc = r.headers["set-cookie"].lower()
    assert "httponly" in sc and "samesite=strict" in sc and "path=/" in sc
    assert c.get("/api/me").json()["nama"] == "Sup"
    c.post("/api/auth/logout")
    assert c.get("/api/me").status_code == 401


def test_login_dibatasi_setelah_lima_kegagalan(seeded):
    c = klien(seeded)
    for _ in range(5):
        assert c.post("/api/auth/login", json={"nomor_hp": "081200000002", "pin": "00000000"}).status_code == 401
    r = c.post("/api/auth/login", json={"nomor_hp": "081200000002", "pin": PIN_PET})
    assert r.status_code == 429  # PIN benar pun ditolak selama diblokir


def test_login_menolak_bidang_asing_dan_pin_pendek(seeded):
    c = klien(seeded)
    assert c.post("/api/auth/login", json={"nomor_hp": "081200000001", "pin": "123"}).status_code == 422
    assert c.post("/api/auth/login", json={"nomor_hp": "081200000001", "pin": PIN_SUP, "x": 1}).status_code == 422


def test_antrean_dan_keputusan(pet):
    a = pet.get("/api/antrean").json()
    assert a["ringkasan"]["perlu_ditinjau"] == 2 and a["ringkasan"]["sudah_diputuskan"] == 0
    assert {o["nama"] for o in a["objek"]} == {"Jalur Utara", "Desa Satu"}  # tidak melihat gunung lain
    oid = a["objek"][0]["id"]
    nama_objek = a["objek"][0]["nama"]
    # validasi
    assert pet.post(f"/api/objek/{oid}/keputusan", json={"tindakan": "dibatasi", "catatan": "  "}).status_code == 422
    assert pet.post(f"/api/objek/{oid}/keputusan", json={"tindakan": "aman", "catatan": "x"}).status_code == 422
    assert pet.post(f"/api/objek/{oid}/keputusan", json={"tindakan": "dibatasi", "catatan": "x" * 2001}).status_code == 422
    r = pet.post(f"/api/objek/{oid}/keputusan", json={"tindakan": "dibatasi", "catatan": "<b>uji</b> titik balik pos 2"})
    assert r.status_code == 201 and r.json()["catatan"].startswith("<b>")  # disimpan apa adanya, frontend memakai textContent
    a2 = pet.get("/api/antrean").json()
    assert a2["ringkasan"]["perlu_ditinjau"] == 1 and a2["ringkasan"]["sudah_diputuskan"] == 1
    # audit mencatat
    au = pet.get("/api/audit").json()
    assert au["rantai_valid"] is True
    assert au["baris"][0]["aksi"] == "keputusan" and au["baris"][0]["objek"] == nama_objek
    assert au["baris"][0]["detail"]["tindakan"] == "dibatasi"


def test_petugas_tidak_bisa_akses_objek_gunung_lain(seeded, pet, sup):
    objek_b = next(o for o in sup.get("/api/antrean").json()["objek"] if o["nama"] == "Jalur B")
    assert pet.get(f"/api/objek/{objek_b['id']}/diff").status_code == 404
    r = pet.post(f"/api/objek/{objek_b['id']}/keputusan", json={"tindakan": "ditutup", "catatan": "x"})
    assert r.status_code == 404


def test_tampil_publik_hanya_supervisor_dan_tanpa_catatan(pet, sup, anon):
    a = pet.get("/api/antrean").json()["objek"][0]["id"]
    r = pet.post(f"/api/objek/{a}/keputusan", json={"tindakan": "ditutup", "catatan": "rahasia internal", "tampil_publik": True})
    assert r.status_code == 403
    r = sup.post(f"/api/objek/{a}/keputusan", json={"tindakan": "ditutup", "catatan": "rahasia internal", "tampil_publik": True})
    assert r.status_code == 201
    g = next(x for x in anon.get("/api/publik/gunung").json() if x["kode"] == "GC-A")
    assert len(g["keputusan_publik"]) == 1
    kp = g["keputusan_publik"][0]
    assert kp["tindakan"] == "Ditutup" and "catatan" not in kp and "rahasia" not in str(g)


def test_perubahan_versi_memunculkan_antrean_lagi_dan_diff(sup, pet):
    a = pet.get("/api/antrean").json()["objek"]
    for o in a:
        assert pet.post(f"/api/objek/{o['id']}/keputusan", json={"tindakan": "tidak_terdampak", "catatan": "ok"}).status_code == 201
    assert pet.get("/api/antrean").json()["ringkasan"]["perlu_ditinjau"] == 0
    import time

    time.sleep(3.1)  # batas aturan lomba: jeda >= 3 detik antar panggilan
    r = sup.post("/api/dev/maju")
    assert r.status_code == 200 and r.json()["versi_baru"] == ["GC-A"]
    q = pet.get("/api/antrean").json()
    assert q["ringkasan"]["perlu_ditinjau"] == 2  # kembali ke antrean karena versi baru
    oid = q["objek"][0]["id"]
    d = pet.get(f"/api/objek/{oid}/diff").json()
    assert d["lama"]["label"] == "v1" and d["baru"]["label"] == "v2"
    assert d["lama"]["level_nama"] == "Waspada" and d["baru"]["level_nama"] == "Siaga"
    kinds = [t["k"] for t in d["token"]]
    assert "del" in kinds and "ins" in kinds
    lama = "".join(t["t"] for t in d["token"] if t["k"] in ("same", "del"))
    baru = "".join(t["t"] for t in d["token"] if t["k"] in ("same", "ins"))
    assert "3 km" in lama and "5 km" in baru and "5 km" not in lama
    assert d["keputusan"] is None


def test_dev_maju_hanya_supervisor_dan_ada_batas(sup, pet):
    assert pet.post("/api/dev/maju").status_code == 403


def test_daftar_objek_supervisor(sup, pet):
    g = sup.get("/api/gunung").json()
    ga = next(x for x in g if x["nama"] == "Gunung Contoh A")
    assert pet.post("/api/objek", json={"nama": "Titik X", "jenis": "titik_kumpul", "gunung_id": ga["id"]}).status_code == 403
    r = sup.post("/api/objek", json={"nama": "Titik X", "jenis": "titik_kumpul", "gunung_id": ga["id"]})
    assert r.status_code == 201
    assert sup.post("/api/objek", json={"nama": "Titik X", "jenis": "titik_kumpul", "gunung_id": ga["id"]}).status_code == 409
    assert sup.post("/api/objek", json={"nama": "Y", "jenis": "titik_kumpul", "gunung_id": ga["id"]}).status_code == 422
    assert sup.post("/api/objek", json={"nama": "Titik Z", "jenis": "kapal", "gunung_id": ga["id"]}).status_code == 422
    assert sup.post("/api/objek", json={"nama": "Titik Z", "jenis": "jalur", "gunung_id": 9999}).status_code == 404


def test_qr_svg_dan_statis(anon):
    r = anon.get("/api/publik/qr.svg")
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg+xml") and b"<svg" in r.content
    h = anon.get("/")
    assert h.status_code == 200 and "VULKARA" in h.text
    assert anon.get("/api/tidak-ada").status_code in (404, 405)


def test_sesi_kedaluwarsa(seeded, settings):
    from datetime import timedelta

    from sqlalchemy import update

    from app.models import Sesi, utcnow

    c = klien(seeded, "081200000001", PIN_SUP)
    assert c.get("/api/me").status_code == 200
    with seeded.state.session_factory() as db:
        db.execute(update(Sesi).values(kedaluwarsa=utcnow() - timedelta(seconds=1)))
        db.commit()
    assert c.get("/api/me").status_code == 401


def test_default_mode_live_di_luar_dev(monkeypatch, tmp_path):
    from app.config import load_settings

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'x.db'}")
    monkeypatch.setenv("APP_SECRET_KEY", "kunci-uji")
    monkeypatch.delenv("MAGMA_MODE", raising=False)
    monkeypatch.delenv("ALLOW_MOCK_DEMO", raising=False)
    monkeypatch.setenv("APP_ENV", "production")
    assert load_settings().magma_mode == "live"
    monkeypatch.setenv("MAGMA_MODE", "mock")
    with pytest.raises(RuntimeError):
        load_settings()
    monkeypatch.setenv("ALLOW_MOCK_DEMO", "true")
    assert load_settings().magma_mode == "mock"
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.delenv("MAGMA_MODE", raising=False)
    monkeypatch.delenv("ALLOW_MOCK_DEMO", raising=False)
    assert load_settings().magma_mode == "mock"
