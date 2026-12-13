"""JendelaLahar: sinyal resmi apa adanya, pemicu membuka jendela, keputusan tercatat, tanpa klaim aman."""
from __future__ import annotations

import json
from datetime import datetime, timedelta

import httpx
import pytest

from app import lahar as LH
from app.db import new_session, utcnow
from app.magma.live import LiveMagmaClient, gabungkan, periode_laporan
from app.magma.pollguard import PollGuard
from app.models import JendelaLahar

from .conftest import masuk
from .test_magma_live import APP_ID, DAFTAR, SECRET, TOKEN, live  # noqa: F401 - fixture live dipakai ulang


def _langkah(client):
    r = client.post("/api/petugas/simulasi/langkah")
    assert r.status_code == 200, r.text


# ----- membaca data resmi tanpa mengubahnya -------------------------------------------------------------


def test_periode_laporan_6_jam_memakai_akhir_periode():
    teks, akhir = periode_laporan(
        "Laporan 6 Jam Aktivitas Gunung Api Semeru. Tanggal 2026-12-13 pukul 06:00-12:00 WIB. https://magma.esdm.go.id/x"
    )
    assert teks == "Laporan 6 Jam Aktivitas Gunung Api Semeru. Tanggal 2026-12-13 pukul 06:00-12:00 WIB"
    assert akhir == datetime(2026, 12, 13, 5, 0)  # 12:00 WIB, bukan 06:00 WIB (awal periode)
    _, akhir24 = periode_laporan("Laporan 24 Jam Aktivitas Gunung Api X. Tanggal 2026-12-12 pukul 00:00-24:00 WITA.")
    assert akhir24 == datetime(2026, 12, 12, 16, 0)
    assert periode_laporan(None) == ("", None) and periode_laporan("teks lain") == ("", None)


def test_gabungkan_membawa_laporan_apa_adanya():
    gempa = ["1 kali gempa Getaran Banjir dengan amplitudo 40.0 mm dan lama gempa 3317.0 detik. ", "20 kali gempa Letusan"]
    var = [
        {
            "gunung_api": {"code": "LEW"},
            "laporan_terakhir": {
                "noticenumber": "202612130600", "tanggal": "2026-12-13", "rekomendasi": "teks",
                "klimatologi": {"deskripsi": "Cuaca berawan hingga hujan. Suhu 22.0-25.0&deg;C. "},
                "gempa": {"deskripsi": gempa},
            },
            "share": {"url": "https://magma.esdm.go.id/volcano/activity-report/abc/detail",
                      "description": "Laporan 6 Jam Aktivitas Gunung Api Ili Lewotolok. Tanggal 2026-12-13 pukul "
                                     "06:00-12:00 WITA. https://magma.esdm.go.id/volcano/activity-report/abc/detail"},
        }
    ]
    d = gabungkan(DAFTAR[:1], var)[0]
    assert d.published_at == datetime(2026, 12, 13, 4, 0)  # 12:00 WITA
    lap = d.mentah["laporan"]
    assert lap["gempa"] == gempa  # tidak dirapikan
    assert lap["klimatologi"] == "Cuaca berawan hingga hujan. Suhu 22.0-25.0&deg;C. "
    assert lap["url_magma"].startswith("https://magma.esdm.go.id/")
    assert LH.kalimat_getaran_banjir(lap["gempa"]) == [gempa[0]]


def test_kalimat_rekomendasi_dikutip_utuh():
    teks = (
        "Rekomendasi\n1. Tidak beraktivitas di sepanjang Besuk Kobokan.\n"
        "3. Mewaspadai potensi awan panas dan lahar di sepanjang Besuk Bang dan Besuk Sat."
    )
    assert LH.kalimat_lahar(teks) == ["3. Mewaspadai potensi awan panas dan lahar di sepanjang Besuk Bang dan Besuk Sat."]
    assert LH.kalimat_menyebut(teks, "besuk  kobokan") == ["1. Tidak beraktivitas di sepanjang Besuk Kobokan."]
    assert LH.kalimat_menyebut(teks, "Kali Gendol") == []
    assert LH.kalimat_menyebut(teks, "Be") == []  # nama terlalu pendek tidak dicocokkan


# ----- alur simulasi -------------------------------------------------------------------------------------


def test_alur_jendela_lahar(client, demo):
    masuk(client, demo["petugas"])
    r = client.get("/api/petugas/lahar")
    assert r.status_code == 200, r.text
    ring = r.json()
    assert ring["meta"]["simulasi"] is True and "berakhirnya jendela tidak berarti aman" in ring["meta"]["catatan_lahar"]
    sim_a = next(i for i in ring["items"] if i["kode"] == "SIM-A")
    # Desa Wates, Desa Jernih Kidul (sungai), Jembatan, Tambang (jenis), Desa Sukamaju (KRB tiruan menyebut lahar).
    assert sim_a["jumlah_objek_alur_sungai"] == 5
    assert sim_a["jendela"] is None and sim_a["jumlah_perlu_ditinjau"] == 0

    d = client.get("/api/petugas/lahar/SIM-A").json()
    wates = next(o for o in d["objek"] if o["nama"] == "Desa Wates")
    assert any(a["jenis"] == "sungai" for a in wates["alasan"])
    sukamaju = next(o for o in d["objek"] if o["nama"] == "Desa Sukamaju")
    krb = next(a for a in sukamaju["alasan"] if a["jenis"] == "krb")
    assert krb["kutipan"][0].startswith("[DATA CONTOH]") and "DATA CONTOH" in krb["sumber"]
    assert d["prakiraan"]["sumber"].startswith("DATA CONTOH")

    client.post("/api/auth/keluar", json={})
    masuk(client, demo["supervisor"])
    _langkah(client)  # langkah 2: rekomendasi menyebut Kali Watu
    d = client.get("/api/petugas/lahar/SIM-A").json()
    assert d["jendela"] is None
    assert any("Kali Watu" in k for k in d["kalimat_lahar"])
    wates = next(o for o in d["objek"] if o["nama"] == "Desa Wates")
    sebut = next(a for a in wates["alasan"] if a["jenis"] == "disebut_rekomendasi")
    assert all(k in d["versi"]["teks_rekomendasi"] for k in sebut["kutipan"])  # kutipan = potongan teks asli
    assert d["letusan_terbaru"] and d["letusan_terbaru"][0]["deskripsi_visual"].startswith("[SIMULASI]")

    _langkah(client)  # langkah 3: laporan mencatat Getaran Banjir + DATA CONTOH hujan melewati ambang contoh
    d = client.get("/api/petugas/lahar/SIM-A").json()
    j = d["jendela"]
    assert j and j["aktif"]
    jenis = {p["jenis"] for p in j["pemicu"]}
    assert {"getaran_banjir", "prakiraan_hujan"} <= jenis
    gb = next(p for p in j["pemicu"] if p["jenis"] == "getaran_banjir")
    assert gb["kutipan"] == ["[SIMULASI] 1 kali gempa Getaran Banjir dengan amplitudo 38 mm dan lama gempa 5400 detik."]
    assert all(o["perlu_ditinjau"] for o in d["objek"])
    assert client.get("/api/petugas/lahar").json()["jumlah_perlu_ditinjau"] == 5

    # Pemicu yang sama tidak membuka jendela kedua.
    with new_session() as db:
        n_jendela = db.query(JendelaLahar).count()
    from app.magma.ingest import tarik_sekali
    from app.runtime import rt

    tarik_sekali(rt().client, rt().settings)
    with new_session() as db:
        assert db.query(JendelaLahar).count() == n_jendela

    # Keputusan: harus untuk jendela aktif dan objek yang ditandai.
    jembatan = next(o for o in d["objek"] if o["jenis"] == "jembatan")
    r = client.post("/api/petugas/lahar/SIM-A/keputusan", json={
        "objek_id": jembatan["id"], "jendela_id": j["id"] + 99, "tindakan": "ditutup", "catatan": "uji"})
    assert r.status_code == 409
    r = client.post("/api/petugas/lahar/SIM-A/keputusan", json={
        "objek_id": jembatan["id"], "jendela_id": j["id"], "tindakan": "ditutup",
        "catatan": "Jembatan ditutup sementara, dijaga petugas desa"})
    assert r.status_code == 201, r.text
    jalur = next(o for o in client.get("/api/petugas/objek").json()["items"] if o["nama"] == "Jalur Pendakian Utara")
    r = client.post("/api/petugas/lahar/SIM-A/keputusan", json={
        "objek_id": jalur["id"], "jendela_id": j["id"], "tindakan": "ditutup", "catatan": "uji"})
    assert r.status_code == 409  # bukan objek alur sungai
    assert client.get("/api/petugas/lahar").json()["jumlah_perlu_ditinjau"] == 4

    # Rekam jejak berantai mencatat pembukaan jendela dan keputusan, dan tetap utuh.
    a = client.get("/api/petugas/audit").json()
    aksi = {x["aksi"] for x in a["items"]}
    assert {"jendela_lahar_dibuka", "keputusan_lahar_dibuat"} <= aksi
    assert a["verifikasi"]["utuh"] is True

    # Jendela berakhir sendiri: keputusan baru ditolak dan alasan menegaskan bukan pernyataan aman.
    with new_session() as db:
        jj = db.get(JendelaLahar, j["id"])
        jj.berakhir_at = utcnow() - timedelta(minutes=1)
        db.commit()
        LH.tutup_kedaluwarsa(db)
    d = client.get("/api/petugas/lahar/SIM-A").json()
    assert d["jendela"] is None
    terakhir = d["riwayat_jendela"][0]
    assert terakhir["aktif"] is False and "bukan pernyataan aman" in terakhir["alasan_tutup"]
    r = client.post("/api/petugas/lahar/SIM-A/keputusan", json={
        "objek_id": jembatan["id"], "jendela_id": j["id"], "tindakan": "ditutup", "catatan": "uji"})
    assert r.status_code == 409


def test_buka_tutup_manual_dan_pengaturan_hanya_supervisor(client, demo):
    masuk(client, demo["petugas"])
    assert client.post("/api/petugas/lahar/SIM-A/jendela/buka", json={"catatan": "uji"}).status_code == 403
    assert client.post("/api/petugas/lahar/SIM-A/pengaturan", json={}).status_code == 403
    client.post("/api/auth/keluar", json={})
    masuk(client, demo["supervisor"])
    r = client.post("/api/petugas/lahar/SIM-A/jendela/buka", json={"catatan": "Peringatan dini cuaca BMKG via grup"})
    assert r.status_code == 201, r.text
    assert r.json()["jendela"]["pemicu"][0]["sumber"].startswith("Keputusan supervisor")
    assert client.post("/api/petugas/lahar/SIM-A/jendela/tutup", json={"catatan": "Hujan reda, dicek lapangan"}).status_code == 200
    assert client.post("/api/petugas/lahar/SIM-A/jendela/tutup", json={"catatan": "lagi"}).status_code == 409
    # Ambang tanpa sumber ditolak; kode adm4 harus berformat kode wilayah.
    assert client.post("/api/petugas/lahar/SIM-A/pengaturan", json={"ambang_mm_3jam": 20}).status_code == 422
    assert client.post("/api/petugas/lahar/SIM-A/pengaturan", json={"adm4_hulu": "35;DROP"}).status_code == 422
    r = client.post("/api/petugas/lahar/SIM-A/pengaturan", json={
        "adm4_hulu": "35.08.01.2001", "ambang_mm_3jam": 25, "sumber_ambang": "SOP BPBD (contoh uji)", "durasi_jam": 12})
    assert r.status_code == 200, r.text
    assert r.json()["pengaturan"]["ambang_mm_3jam"] == 25


def test_lokasi_objek_divalidasi_dan_hanya_supervisor(client, demo):
    masuk(client, demo["supervisor"])
    o = client.get("/api/petugas/objek").json()["items"][0]
    assert client.post(f"/api/petugas/objek/{o['id']}/lokasi", json={"lat": -7.2}).status_code == 422
    assert client.post(f"/api/petugas/objek/{o['id']}/lokasi", json={"lat": 50, "lon": 110}).status_code == 422
    r = client.post(f"/api/petugas/objek/{o['id']}/lokasi", json={"lat": -7.26, "lon": 110.27, "sungai": "Kali Watu"})
    assert r.status_code == 200, r.text
    assert r.json()["objek"]["sungai"] == "Kali Watu"
    client.post("/api/auth/keluar", json={})
    masuk(client, demo["petugas"])
    assert client.post(f"/api/petugas/objek/{o['id']}/lokasi", json={"sungai": "x"}).status_code == 403


def test_publik_tidak_memuat_data_internal_lahar(client, demo):
    _ = demo
    d = client.get("/api/publik/gunung/SIM-A").json()
    assert d["laporan_terakhir"]["periode"].startswith("[SIMULASI]")
    teks = json.dumps(d)
    assert "jendela" not in teks and "catatan" not in teks.replace("catatan_lahar", "")
    assert client.get("/api/petugas/lahar").status_code == 401


# ----- sumber di luar MAGMA: BMKG ------------------------------------------------------------------------

CONTOH_BMKG = {
    "lokasi": {"adm4": "35.08.01.2001", "desa": "Tegalrejo", "kecamatan": "Tempursari", "kotkab": "Lumajang",
               "provinsi": "Jawa Timur", "lat": -8.3, "lon": 112.9},
    "data": [{"cuaca": [[
        {"datetime": "2026-12-13T07:00:00Z", "tp": 0, "weather_desc": "Berawan", "utc_datetime": "2026-12-13 07:00:00",
         "local_datetime": "2026-12-13 14:00:00"},
        {"datetime": "2026-12-13T10:00:00Z", "tp": 31.4, "weather_desc": "Hujan Lebat", "utc_datetime": "2026-12-13 10:00:00",
         "local_datetime": "2026-12-13 17:00:00"},
    ]]}],
}


def test_parse_bmkg_apa_adanya_dan_mengikuti_redirect():
    def server(req: httpx.Request) -> httpx.Response:
        if req.url.host == "api.bmkg.go.id":
            return httpx.Response(301, headers={"location": "https://www.bmkg.go.id/publik/cuaca/35.08.01.2001"})
        return httpx.Response(200, json=CONTOH_BMKG)

    data = LH.ambil_bmkg("https://api.bmkg.go.id", "35.08.01.2001", httpx.MockTransport(server))
    lokasi, slot = LH.parse_bmkg(data)
    assert lokasi["desa"] == "Tegalrejo"
    assert slot[1] == {"waktu_lokal": "2026-12-13 17:00:00", "waktu_utc": "2026-12-13 10:00:00", "tp": 31.4,
                       "cuaca": "Hujan Lebat"}


# ----- klien live: VEN, cek lokasi publik, dan Retry-After ---------------------------------------------------


def test_live_ven_dan_cek_lokasi(live):  # noqa: F811
    permintaan = []

    def server(req: httpx.Request) -> httpx.Response:
        permintaan.append(req)
        if req.url.path == "/data/api/login/stakeholder":
            return httpx.Response(200, json={"token": TOKEN})
        if req.url.path == "/data/api/public/geohazard/my-location":
            assert "authorization" not in req.headers  # endpoint publik: token tidak dikirim
            return httpx.Response(200, json={"success": True, "data": {
                "provinsi": "JAWA TIMUR", "kab_kota": "LUMAJANG",
                "volcano": {"id": 305, "namobj": "SEMERU", "indga": 2, "remark": "berpotensi terlanda aliran lahar"},
                "volcano_advisory": None, "earthquake": {"kelas": "x"}}})
        assert req.headers.get("authorization") == f"Bearer {TOKEN}"
        if req.url.path == "/data/api/v2/volcano/ven":
            return httpx.Response(200, json={"data": [{
                "id": "u-1", "code_ga": "SMR", "local_datetime": "2026-12-13 13:14:00", "time_zone": "WIB",
                "iso_datetime": "2026-12-13T06:14:00Z", "tingkat_aktivitas": "Level III (Siaga)",
                "deskripsi": {"visual": "Telah terjadi erupsi G. Semeru"}, "share": {"url": "https://magma.esdm.go.id/v"}}]})
        return httpx.Response(404)

    c = LiveMagmaClient(live, PollGuard(sleep=lambda _x: None), transport=httpx.MockTransport(server))
    ven = c.ambil_letusan()
    assert ven[0]["waktu"] == datetime(2026, 12, 13, 6, 14) and ven[0]["waktu_lokal"] == "2026-12-13 13:14:00 WIB"
    lok = c.cek_lokasi(-8.155, 112.985)
    assert lok["volcano"] == {"namobj": "SEMERU", "indga": 2, "remark": "berpotensi terlanda aliran lahar"}
    assert "earthquake" not in lok  # hanya bagian gunung api yang disimpan


def test_live_menghormati_retry_after(live):  # noqa: F811
    hitung = {"n": 0}

    def server(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/data/api/login/stakeholder":
            return httpx.Response(200, json={"token": TOKEN})
        hitung["n"] += 1
        return httpx.Response(429, headers={"Retry-After": "120"}, json={"message": "Rate limit exceeded"})

    c = LiveMagmaClient(live, PollGuard(sleep=lambda _x: None), transport=httpx.MockTransport(server))
    with pytest.raises(RuntimeError, match="HTTP 429"):
        c.ambil_letusan()
    with pytest.raises(RuntimeError, match="Retry-After"):
        c.ambil_letusan()
    assert hitung["n"] == 1  # permintaan kedua tidak dikirim


def test_migrasi_kolom_objek_untuk_basis_data_lama(tmp_path):
    import sqlite3

    from app.db import create_all, init_engine

    db = tmp_path / "lama.db"
    con = sqlite3.connect(db)
    con.execute(
        "CREATE TABLE objek (id INTEGER PRIMARY KEY, gunung_id INTEGER, jenis VARCHAR(20), nama VARCHAR(200), "
        "keterangan TEXT, aktif BOOLEAN, dibuat_at DATETIME, dibuat_oleh_id INTEGER)"
    )
    con.execute("INSERT INTO objek (gunung_id, jenis, nama, keterangan, aktif) VALUES (1, 'desa', 'Lama', '', 1)")
    con.commit()
    con.close()
    init_engine(f"sqlite:///{db}")
    create_all()
    con = sqlite3.connect(db)
    kolom = {r[1] for r in con.execute("PRAGMA table_info(objek)")}
    assert {"lat", "lon", "sungai"} <= kolom
    assert con.execute("SELECT nama, sungai FROM objek").fetchone() == ("Lama", "")
