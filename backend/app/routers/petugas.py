"""Fungsi petugas dan supervisor: antrean tinjau (5.2), keputusan per objek (5.3), rekam jejak (5.4)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, state
from .. import layanan as L
from ..db import get_db, iso, utcnow
from ..diff import banding_kata
from ..magma.ingest import KUNCI_GALAT, KUNCI_SUKSES, tarik_sekali, versi_terbaru
from ..magma.simulasi import LANGKAH, SimulatedMagmaClient
from ..models import TINDAKAN, AuditLog, Gunung, Keputusan, Objek, Pengguna
from ..runtime import rt
from ..schemas import KeputusanIn, ObjekIn, ObjekLokasiIn, PublikIn
from ..security import pengguna_saat_ini, wajib_supervisor

router = APIRouter(prefix="/api/petugas", tags=["petugas"])

KodeOpsional = Query(default=None, min_length=1, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")


def _objek_berwenang(db: Session, objek_id: int, p: Pengguna) -> Objek:
    o = db.get(Objek, objek_id)
    if o is None or not o.aktif or o.gunung.sumber != rt().settings.mode_data:
        raise HTTPException(404, "Objek tidak ditemukan")
    if not p.boleh_gunung(o.gunung.kode):
        raise HTTPException(403, "Gunung ini di luar wewenang Anda")
    return o


@router.get("/antrean")
def antrean(db: Session = Depends(get_db), p: Pengguna = Depends(pengguna_saat_ini)):
    s = rt().settings
    items = []
    for st in L.status_objek(db, s, p):
        if not st.perlu_ditinjau:
            continue
        v = st.versi_terbaru
        k = st.keputusan_terakhir
        items.append(
            {
                "objek": {
                    "id": st.objek.id,
                    "nama": st.objek.nama,
                    "jenis": st.objek.jenis,
                    "jenis_label": L.JENIS_OBJEK[st.objek.jenis],
                },
                "gunung": {"kode": st.objek.gunung.kode, "nama": st.objek.gunung.nama},
                "versi_terbaru": L.versi_dict(v, s, teks=False),
                "keputusan_terakhir": L.keputusan_dict(k, dengan_catatan=False) if k else None,
                # Objek baru yang didaftarkan setelah versi terbit mulai menunggu sejak didaftarkan.
                "menunggu_sejak": iso(max(v.diambil_at, st.objek.dibuat_at)),
            }
        )
    items.sort(key=lambda i: i["menunggu_sejak"])
    return {"meta": L.meta(db, s), "jumlah_perlu_ditinjau": len(items), "items": items}


@router.get("/objek")
def daftar_objek(
    gunung: str | None = KodeOpsional, db: Session = Depends(get_db), p: Pengguna = Depends(pengguna_saat_ini)
):
    s = rt().settings
    hasil = []
    for st in L.status_objek(db, s, p, gunung):
        d = L.objek_dict(st)
        if d["keputusan_terakhir"]:
            d["keputusan_terakhir"]["tampil_publik"] = st.keputusan_terakhir.tampil_publik
        hasil.append(d)
    return {"items": hasil}


@router.get("/objek/{objek_id}")
def detail_objek(objek_id: int, db: Session = Depends(get_db), p: Pengguna = Depends(pengguna_saat_ini)):
    s = rt().settings
    o = _objek_berwenang(db, objek_id, p)
    st = L.StatusObjek(o, versi_terbaru(db, o.gunung_id), L.keputusan_terakhir(db, o.id))
    pembanding = L.versi_pembanding(db, st)
    terbaru = st.versi_terbaru
    diff = []
    if terbaru is not None:
        diff = banding_kata(pembanding.teks_rekomendasi if pembanding else "", terbaru.teks_rekomendasi)
    riwayat = db.scalars(select(Keputusan).where(Keputusan.objek_id == o.id).order_by(Keputusan.id.desc()))
    return {
        "meta": L.meta(db, s),
        "objek": L.objek_dict(st),
        "versi_terbaru": L.versi_dict(terbaru, s) if terbaru else None,
        "versi_pembanding": L.versi_dict(pembanding, s) if pembanding else None,
        "diff": diff,
        "riwayat_keputusan": [L.keputusan_dict(k) for k in riwayat],
        "pilihan_tindakan": [{"kode": k, "label": v} for k, v in TINDAKAN.items()],
    }


@router.post("/objek/{objek_id}/keputusan", status_code=201)
def buat_keputusan(
    objek_id: int, body: KeputusanIn, db: Session = Depends(get_db), p: Pengguna = Depends(pengguna_saat_ini)
):
    o = _objek_berwenang(db, objek_id, p)
    terbaru = versi_terbaru(db, o.gunung_id)
    if terbaru is None:
        raise HTTPException(409, "Belum ada versi rekomendasi untuk gunung ini")
    if body.versi_id != terbaru.id:
        # Keputusan harus terikat pada versi yang benar-benar ditinjau, dan itu harus yang terbaru.
        raise HTTPException(409, "Ada versi rekomendasi yang lebih baru. Muat ulang dan tinjau lagi.")
    k = Keputusan(objek_id=o.id, versi_id=terbaru.id, pengguna_id=p.id, tindakan=body.tindakan, catatan=body.catatan)
    db.add(k)
    db.flush()
    audit.catat(
        db,
        "keputusan_dibuat",
        "keputusan",
        k.id,
        {
            "objek_id": o.id,
            "objek": o.nama,
            "gunung": o.gunung.kode,
            "versi_id": terbaru.id,
            "versi_nomor": terbaru.nomor,
            "versi_hash": terbaru.hash_isi,
            "tindakan": body.tindakan,
            "catatan": body.catatan,
        },
        aktor=p,
    )
    db.refresh(k)
    return {"keputusan": L.keputusan_dict(k)}


@router.post("/objek", status_code=201)
def buat_objek(body: ObjekIn, db: Session = Depends(get_db), p: Pengguna = Depends(wajib_supervisor)):
    s = rt().settings
    g = db.scalar(select(Gunung).where(Gunung.kode == body.gunung_kode, Gunung.sumber == s.mode_data))
    if g is None:
        raise HTTPException(404, "Gunung tidak ditemukan")
    if not p.boleh_gunung(g.kode):
        raise HTTPException(403, "Gunung ini di luar wewenang Anda")
    o = Objek(
        gunung_id=g.id, jenis=body.jenis, nama=body.nama, keterangan=body.keterangan, dibuat_oleh_id=p.id,
        lat=body.lat, lon=body.lon, sungai=body.sungai,
    )
    db.add(o)
    db.flush()
    audit.catat(
        db,
        "objek_didaftarkan",
        "objek",
        o.id,
        {"gunung": g.kode, "jenis": o.jenis, "nama": o.nama, "sungai": o.sungai, "lat": o.lat, "lon": o.lon},
        aktor=p,
    )
    db.refresh(o)
    st = L.StatusObjek(o, versi_terbaru(db, g.id), None)
    return {"objek": L.objek_dict(st)}


@router.post("/objek/{objek_id}/lokasi")
def ubah_lokasi_objek(
    objek_id: int, body: ObjekLokasiIn, db: Session = Depends(get_db), p: Pengguna = Depends(wajib_supervisor)
):
    """Koordinat dan sungai objek untuk JendelaLahar. Cek lokasi ke MAGMA dilakukan penarik pada putaran berikutnya."""
    o = _objek_berwenang(db, objek_id, p)
    sebelum = {"sungai": o.sungai, "lat": o.lat, "lon": o.lon}
    o.lat, o.lon, o.sungai = body.lat, body.lon, body.sungai
    db.flush()
    audit.catat(
        db,
        "objek_lokasi_diubah",
        "objek",
        o.id,
        {"objek": o.nama, "sebelum": sebelum, "sesudah": {"sungai": o.sungai, "lat": o.lat, "lon": o.lon}},
        aktor=p,
    )
    db.refresh(o)
    st = L.StatusObjek(o, versi_terbaru(db, o.gunung_id), L.keputusan_terakhir(db, o.id))
    return {"objek": L.objek_dict(st)}


@router.post("/keputusan/{keputusan_id}/publik")
def atur_publik(
    keputusan_id: int, body: PublikIn, db: Session = Depends(get_db), p: Pengguna = Depends(wajib_supervisor)
):
    k = db.get(Keputusan, keputusan_id)
    if k is None:
        raise HTTPException(404, "Keputusan tidak ditemukan")
    _objek_berwenang(db, k.objek_id, p)
    k.tampil_publik = body.tampil_publik
    k.publik_oleh_id = p.id
    k.publik_at = utcnow()
    db.flush()
    audit.catat(
        db, "keputusan_publik_diatur", "keputusan", k.id, {"tampil_publik": body.tampil_publik}, aktor=p
    )
    db.refresh(k)
    return {"keputusan": L.keputusan_dict(k)}


@router.get("/gunung")
def gunung(db: Session = Depends(get_db), p: Pengguna = Depends(pengguna_saat_ini)):
    s = rt().settings
    status = L.status_objek(db, s, p)
    items = []
    for g in L.daftar_gunung(db, s):
        if not p.boleh_gunung(g.kode):
            continue
        milik = [st for st in status if st.objek.gunung_id == g.id]
        d = L.gunung_ringkas(db, g, s)
        d["jumlah_objek"] = len(milik)
        d["jumlah_perlu_ditinjau"] = sum(1 for st in milik if st.perlu_ditinjau)
        items.append(d)
    return {"meta": L.meta(db, s), "items": items}


@router.get("/audit")
def rekam_jejak(
    limit: int = Query(default=100, ge=1, le=1000),
    db: Session = Depends(get_db),
    p: Pengguna = Depends(wajib_supervisor),
):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit))
    return {
        "verifikasi": audit.verifikasi_rantai(db).as_dict(),
        "items": [
            {
                "id": r.id,
                "waktu": iso(r.waktu),
                "aktor": r.aktor_nama,
                "aksi": r.aksi,
                "entitas": r.entitas,
                "entitas_id": r.entitas_id,
                "data": json.loads(r.data_json),
                "hmac": r.hmac,
                "hmac_sebelumnya": r.hmac_sebelumnya,
            }
            for r in rows
        ],
    }


@router.get("/penarik")
def penarik(db: Session = Depends(get_db), p: Pengguna = Depends(pengguna_saat_ini)):
    s = rt().settings
    d = {
        "mode_data": s.mode_data,
        "interval_detik": s.poll_interval_seconds,
        "terakhir_sukses": state.get(db, KUNCI_SUKSES),
        "terakhir_galat": state.get(db, KUNCI_GALAT),
        "langkah_simulasi": None,
        "jumlah_langkah_simulasi": None,
    }
    if isinstance(rt().client, SimulatedMagmaClient):
        d["langkah_simulasi"] = rt().client.langkah(db) + 1
        d["jumlah_langkah_simulasi"] = len(LANGKAH)
    return d


@router.post("/simulasi/langkah")
def langkah_simulasi(db: Session = Depends(get_db), p: Pengguna = Depends(wajib_supervisor)):
    client = rt().client
    if not rt().settings.simulasi or not isinstance(client, SimulatedMagmaClient):
        raise HTTPException(409, "Hanya tersedia di mode SIMULASI")
    langkah = client.maju(db)
    audit.catat(db, "simulasi_langkah", "simulasi", None, {"langkah": langkah + 1}, aktor=p)
    baru = tarik_sekali(client, rt().settings)
    return {"langkah_simulasi": langkah + 1, "versi_baru": baru}
