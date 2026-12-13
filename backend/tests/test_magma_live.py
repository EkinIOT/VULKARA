"""Klien MAGMA live diuji terhadap server tiruan berbentuk contoh respons di dokumentasi resmi (tanpa jaringan)."""
from __future__ import annotations

import logging
import stat
from datetime import datetime

import httpx
import pytest

from app.db import new_session
from app.magma.ingest import simpan
from app.magma.live import LiveMagmaClient, gabungkan
from app.magma.pollguard import PollGuard

from .conftest import buat_settings

APP_ID = "11111111-2222-3333-4444-555555555555"
SECRET = "rahasia-uji-jangan-bocor"
TOKEN = "token-uji-123"

DAFTAR = [
    {
        "ga_code": "LEW", "smithsonian_id": 264230, "ga_nama_gapi": "Ili Lewotolok", "ga_kab_gapi": "Larantuka",
        "ga_prov_gapi": "Nusa Tenggara Timur", "ga_koter_gapi": "Larantuka", "ga_elev_gapi": 1423,
        "ga_lon_gapi": 123.505, "ga_lat_gapi": -8.272, "ga_status": 2, "has_vona": False,
        "url": "https://vsi.esdm.go.id/data/api/v2/volcano/var/LEW",
        "since": {"date": "2026-07-14", "timezone_type": 8, "timezone": "Asia/Makassar"},
    },
    {
        "ga_code": "CER", "smithsonian_id": 263250, "ga_nama_gapi": "Ciremai", "ga_kab_gapi": "Kuningan",
        "ga_prov_gapi": "Jawa Barat", "ga_koter_gapi": "Kuningan", "ga_elev_gapi": 3078,
        "ga_lon_gapi": 108.4, "ga_lat_gapi": -6.892, "ga_status": 1, "has_vona": False,
        "url": "https://vsi.esdm.go.id/data/api/v2/volcano/var/CER",
        "since": {"date": "2026-07-14", "timezone_type": 7, "timezone": "Asia/Jakarta"},
    },
]

REK_LEW = "1. Masyarakat di sekitar G. Ili Lewotolok ... radius 2 km dan 3 km sektor selatan dan tenggara.\n\n2. Mewaspadai &deg; ..."
VAR = [
    {
        # Tingkat di VAR sengaja berbeda dari daftar: tingkat resmi diambil dari daftar.
        "gunung_api": {"code": "LEW", "nama": "Ili Lewotolok", "status": 3},
        "laporan_terakhir": {"noticenumber": "202612042400", "tanggal": "2026-12-04", "rekomendasi": REK_LEW},
    },
]


class ServerTiruan:
    def __init__(self, status_data=200):
        self.login = 0
        self.permintaan: list[httpx.Request] = []
        self.status_data = status_data

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.permintaan.append(req)
        if req.url.path == "/data/api/login/stakeholder":
            assert req.method == "POST"
            if req.url.params.get("app_id") != APP_ID or req.url.params.get("secret_key") != SECRET:
                return httpx.Response(401, json={"message": "Invalid app_id or secret_key"})
            self.login += 1
            return httpx.Response(200, json={"token": TOKEN, "type": "Bearer", "days_remaining": 600,
                                             "expired_at": "2028-04-09 00:00:00"})
        if req.headers.get("authorization") != f"Bearer {TOKEN}":
            return httpx.Response(401, json={"message": "Unauthenticated"})
        if self.status_data != 200:
            return httpx.Response(self.status_data, json={"message": "x"})
        if req.url.path == "/data/api/v2/volcano/list":
            return httpx.Response(200, json=DAFTAR)
        if req.url.path == "/data/api/v2/volcano/var":
            return httpx.Response(200, json=VAR)
        return httpx.Response(404)


@pytest.fixture
def live(tmp_path):
    from app import audit
    from app.db import create_all, init_engine

    s = buat_settings(
        tmp_path, mode_data="live", magma_base_url="https://vsi.esdm.go.id/data",
        magma_app_id=APP_ID, magma_secret_key=SECRET,
    )
    init_engine(s.database_url)
    create_all()
    audit.set_key(s.audit_hmac_key)
    return s


def _client(s, server):
    return LiveMagmaClient(s, PollGuard(sleep=lambda _x: None), transport=httpx.MockTransport(server))


def test_login_sekali_token_disimpan_dan_dipakai_ulang(live, caplog):
    caplog.set_level(logging.DEBUG)
    server = ServerTiruan()
    data = _client(live, server).ambil_status()
    assert server.login == 1
    assert [r.url.path for r in server.permintaan] == [
        "/data/api/login/stakeholder", "/data/api/v2/volcano/list", "/data/api/v2/volcano/var",
    ]
    assert stat.S_IMODE(live.magma_token_file.stat().st_mode) == 0o600
    assert live.magma_token_file.read_text() == TOKEN
    # Secret key tidak pernah muncul di log.
    assert SECRET not in caplog.text

    # Proses baru (misalnya setelah restart) memakai token tersimpan tanpa login lagi.
    server2 = ServerTiruan()
    _client(live, server2).ambil_status()
    assert server2.login == 0
    assert len(data) == 2


def test_pemetaan_sesuai_sumber(live):
    lew, cer = gabungkan(DAFTAR, VAR)
    assert lew.kode == "LEW" and lew.nama == "Ili Lewotolok"
    assert lew.level == 2 and lew.level_label == "Level II (Waspada)"  # dari daftar, bukan VAR
    assert lew.teks_rekomendasi == REK_LEW  # apa adanya, termasuk entitas HTML
    assert lew.wilayah == "Larantuka, Nusa Tenggara Timur"
    # 4 Des 2026 pukul 24.00 WITA = 4 Des 2026 16.00 UTC
    assert lew.published_at == datetime(2026, 12, 4, 16, 0)
    # Gunung tanpa laporan VAR tetap tampil dengan status resmi, tanpa teks rekaan.
    assert cer.level_label == "Level I (Normal)" and cer.teks_rekomendasi == "" and cer.published_at is None


def test_laporan_harian_tanpa_perubahan_isi_bukan_versi_baru(live):
    with new_session() as db:
        assert simpan(db, gabungkan(DAFTAR, VAR), "live") == 2
        besok = [dict(VAR[0], laporan_terakhir=dict(VAR[0]["laporan_terakhir"], noticenumber="202612052400",
                                                     tanggal="2026-12-05"))]
        assert simpan(db, gabungkan(DAFTAR, besok), "live") == 0
        ubah = [dict(VAR[0], laporan_terakhir=dict(VAR[0]["laporan_terakhir"], rekomendasi="teks baru"))]
        assert simpan(db, gabungkan(DAFTAR, ubah), "live") == 1


def test_kredensial_salah_tidak_login_ulang_dalam_satu_jam(live):
    salah = buat_settings(
        live.magma_token_file.parent, mode_data="live", magma_base_url="https://vsi.esdm.go.id/data",
        magma_app_id=APP_ID, magma_secret_key="salah",
    )
    server = ServerTiruan()
    with pytest.raises(RuntimeError, match="HTTP 401") as e:
        _client(salah, server).ambil_status()
    assert "salah" not in str(e.value).replace("Login MAGMA gagal", "")  # secret tidak ikut di pesan galat
    # Percobaan kedua dalam satu jam ditahan PollGuard sebelum menyentuh server.
    n = len(server.permintaan)
    with pytest.raises(Exception, match="Login MAGMA terakhir"):
        _client(salah, server).ambil_status()
    assert len(server.permintaan) == n


def test_galat_data_tidak_memicu_login_baru(live):
    server = ServerTiruan(status_data=429)
    with pytest.raises(RuntimeError, match="HTTP 429"):
        _client(live, server).ambil_status()
    assert server.login == 1


def test_hasil_login_tercatat(live):
    from app import state

    with pytest.raises(RuntimeError):
        _client(buat_settings(live.magma_token_file.parent, mode_data="live",
                              magma_base_url="https://vsi.esdm.go.id/data", magma_app_id=APP_ID,
                              magma_secret_key="salah"), ServerTiruan()).ambil_status()
    with new_session() as db:
        hasil = state.get(db, "magma_login_hasil")
    assert "HTTP 401" in hasil["hasil"] and "salah" not in hasil["hasil"]


def test_gagal_koneksi_tidak_dihitung_sebagai_login(live):
    from app import state

    def putus(_req):
        raise httpx.ConnectError("Name or service not known")

    with pytest.raises(httpx.ConnectError):
        _client(live, putus).ambil_status()
    with new_session() as db:
        assert state.get(db, "magma_login_terakhir") is None
        assert "tidak terhubung" in state.get(db, "magma_login_hasil")["hasil"]
    # Setelah jaringan pulih, login langsung boleh.
    server = ServerTiruan()
    _client(live, server).ambil_status()
    assert server.login == 1


def test_token_awal_dari_lingkungan_tanpa_login(live, monkeypatch):  # noqa: F811
    """MAGMA_TOKEN (variabel lingkungan server) dipakai bila berkas token belum ada: mulai ulang tidak memakai
    jatah login 1x/jam. Bila token itu ditolak (401), jalur login ulang biasa tetap berlaku."""
    import dataclasses

    s = dataclasses.replace(live, magma_token_awal=TOKEN)
    assert not s.magma_token_file.exists()
    login = {"n": 0}

    def server(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/data/api/login/stakeholder":
            login["n"] += 1
            return httpx.Response(200, json={"token": "token-baru"})
        assert req.headers.get("authorization") == f"Bearer {TOKEN}"
        return httpx.Response(200, json=DAFTAR if req.url.path.endswith("/volcano/list") else VAR)

    c = LiveMagmaClient(s, PollGuard(sleep=lambda _x: None), transport=httpx.MockTransport(server))
    assert len(c.ambil_status()) == len(DAFTAR)
    assert login["n"] == 0
