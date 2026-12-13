"""Alur demo inti: rekomendasi berubah → objek ditandai → petugas memutuskan → jejak tercatat → publik membaca."""
from __future__ import annotations

from app import layanan as L
from app.db import new_session
from app.magma.ingest import simpan
from app.magma.simulasi import SimulatedMagmaClient

from .conftest import masuk


def _langkah(client):
    r = client.post("/api/petugas/simulasi/langkah")
    assert r.status_code == 200, r.text
    return r.json()


def test_publik_memuat_atribusi_dan_tanpa_login(client, demo):
    r = client.get("/api/publik/gunung")
    assert r.status_code == 200
    body = r.json()
    assert body["meta"]["sumber"] == "MAGMA Indonesia, PVMBG"
    assert "bukan kanal peringatan resmi PVMBG" in body["meta"]["disclaimer"]
    assert "bukan berarti tidak ada bahaya" in body["meta"]["disclaimer"]
    assert body["meta"]["simulasi"] is True
    for g in body["items"]:
        assert g["published_at"] and g["diperbarui_at"]


def test_status_publik_sama_dengan_data_tersimpan(client, demo):
    """Status yang tampil harus persis sama dengan sumber (Ketentuan Teknis 8.2)."""
    sumber = {d.kode: d for d in SimulatedMagmaClient().ambil_status()}
    for g in client.get("/api/publik/gunung").json()["items"]:
        d = client.get(f"/api/publik/gunung/{g['kode']}").json()
        assert d["versi"]["level_label"] == sumber[g["kode"]].level_label
        assert d["versi"]["teks_rekomendasi"] == sumber[g["kode"]].teks_rekomendasi


def test_versi_baru_hanya_bila_isi_berubah(app, demo):
    data = SimulatedMagmaClient().ambil_status()
    with new_session() as db:
        assert simpan(db, data, "simulasi") == 0  # isi sama → tidak ada versi baru


def test_alur_lengkap(client, demo):
    masuk(client, demo["supervisor"])
    # Awalnya semua objek belum pernah diputuskan → semua di antrean.
    awal = client.get("/api/petugas/antrean").json()
    assert awal["jumlah_perlu_ditinjau"] == 9

    # Putuskan semua objek pada versi saat ini.
    for it in awal["items"]:
        r = client.post(
            f"/api/petugas/objek/{it['objek']['id']}/keputusan",
            json={"versi_id": it["versi_terbaru"]["id"], "tindakan": "tidak_ada_perubahan", "catatan": "dicek"},
        )
        assert r.status_code == 201, r.text
    assert client.get("/api/petugas/antrean").json()["jumlah_perlu_ditinjau"] == 0

    # Rekomendasi Gunung Contoh A berubah → delapan objek SIM-A kembali ke antrean, SIM-B tidak.
    assert _langkah(client)["versi_baru"] == 1
    antre = client.get("/api/petugas/antrean").json()
    assert antre["jumlah_perlu_ditinjau"] == 8
    assert {i["gunung"]["kode"] for i in antre["items"]} == {"SIM-A"}

    # Detail objek: perbandingan kata dengan versi yang terakhir diputuskan.
    objek_id = antre["items"][0]["objek"]["id"]
    d = client.get(f"/api/petugas/objek/{objek_id}").json()
    assert d["versi_pembanding"]["nomor"] == 1 and d["versi_terbaru"]["nomor"] == 2
    tambah = "".join(x["teks"] for x in d["diff"] if x["op"] == "tambah")
    hapus = "".join(x["teks"] for x in d["diff"] if x["op"] == "hapus")
    assert "4" in tambah and "3" in hapus and "Kali Watu" in tambah
    assert "".join(x["teks"] for x in d["diff"] if x["op"] != "hapus") == d["versi_terbaru"]["teks_rekomendasi"]

    # Keputusan pada versi lama ditolak (harus terikat pada versi yang ditinjau = terbaru).
    r = client.post(
        f"/api/petugas/objek/{objek_id}/keputusan",
        json={"versi_id": d["versi_pembanding"]["id"], "tindakan": "ditutup", "catatan": "salah versi"},
    )
    assert r.status_code == 409

    r = client.post(
        f"/api/petugas/objek/{objek_id}/keputusan",
        json={"versi_id": d["versi_terbaru"]["id"], "tindakan": "ditutup", "catatan": "radius meluas, jalur ditutup"},
    )
    assert r.status_code == 201
    kid = r.json()["keputusan"]["id"]

    # Belum tampil publik sampai supervisor menandainya.
    kode = antre["items"][0]["gunung"]["kode"]
    assert client.get(f"/api/publik/gunung/{kode}").json()["keputusan_publik"] == []
    assert client.post(f"/api/petugas/keputusan/{kid}/publik", json={"tampil_publik": True}).status_code == 200
    pub = client.get(f"/api/publik/gunung/{kode}").json()
    assert len(pub["keputusan_publik"]) == 1
    assert pub["keputusan_publik"][0]["tindakan"] == "ditutup"
    assert pub["label_keputusan"] == L.LABEL_KEPUTUSAN
    # Catatan internal tidak pernah ikut tampil di publik.
    assert "radius meluas" not in str(pub)

    # Rekam jejak utuh dan memuat keputusan tadi.
    a = client.get("/api/petugas/audit").json()
    assert a["verifikasi"]["utuh"] is True
    assert any(x["aksi"] == "keputusan_dibuat" and x["entitas_id"] == kid for x in a["items"])


def test_qr_svg(client, demo):
    r = client.get("/api/publik/gunung/SIM-A/qr.svg")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/svg+xml")
    assert b"<svg" in r.content


def test_data_kedaluwarsa_ditandai(client, demo, settings):
    from datetime import timedelta

    from app.db import utcnow
    from app.models import VersiRekomendasi

    with new_session() as db:
        for v in db.query(VersiRekomendasi):
            v.dicek_at = utcnow() - timedelta(seconds=settings.stale_after_seconds + 60)
        db.commit()
    items = client.get("/api/publik/gunung").json()["items"]
    assert all(g["kedaluwarsa"] for g in items)
