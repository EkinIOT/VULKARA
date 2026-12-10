from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import verifikasi_rantai
from ..deps import get_db, supervisor_wajib, user_wajib
from ..models import AuditLog, Gunung, User, VersiRekomendasi
from ..schemas import KeputusanIn, ObjekIn
from ..scheduler import jalankan_sekali
from ..magma_client import MagmaRateLimited
from ..services import (
    JENIS, TINDAKAN, AturanDilanggar, ItemAntrean, ambil_objek_untuk_user, boleh_akses, catat_keputusan,
    daftarkan_objek, diff_kata, keputusan_terakhir, susun_antrean, versi_sebelumnya, versi_terbaru,
)

router = APIRouter(prefix="/api")


def _iso(dt):
    return dt.isoformat() if dt else None


def _ver(v: VersiRekomendasi | None):
    if v is None:
        return None
    return {
        "nomor": v.nomor, "label": f"v{v.nomor}", "level": v.level, "level_nama": v.level_nama,
        "dipublikasikan_pada": _iso(v.dipublikasikan_pada), "diambil_pada": _iso(v.diambil_pada),
    }


def _k(k):
    if k is None:
        return None
    return {
        "tindakan": k.tindakan, "tindakan_teks": TINDAKAN[k.tindakan], "catatan": k.catatan,
        "waktu": _iso(k.dibuat_pada), "oleh": k.user.nama, "tampil_publik": k.tampil_publik,
    }


def _item(i: ItemAntrean):
    return {
        "id": i.objek.id, "nama": i.objek.nama, "jenis": i.objek.jenis, "jenis_teks": JENIS[i.objek.jenis],
        "gunung": {"id": i.gunung.id, "nama": i.gunung.nama},
        "versi_lama": _ver(i.versi_lama), "versi_baru": _ver(i.versi_baru),
        "status": i.status, "keputusan": _k(i.keputusan),
    }


def _atur(exc: AturanDilanggar):
    return HTTPException(status_code=exc.status, detail=exc.pesan)


@router.get("/tindakan")
def daftar_tindakan(_: User = Depends(user_wajib)):
    return [{"id": k, "text": v} for k, v in TINDAKAN.items()]


@router.get("/gunung")
def gunung_saya(user: User = Depends(user_wajib), db: Session = Depends(get_db)):
    q = select(Gunung).order_by(Gunung.nama)
    if user.gunung_id is not None:
        q = q.where(Gunung.id == user.gunung_id)
    return [{"id": g.id, "nama": g.nama, "wilayah": g.wilayah} for g in db.scalars(q)]


@router.get("/antrean")
def antrean(request: Request, user: User = Depends(user_wajib), db: Session = Depends(get_db)):
    items = susun_antrean(db, user)
    perlu = sum(1 for i in items if i.status == "perlu_ditinjau")
    putus = sum(1 for i in items if i.status == "sudah_diputuskan")
    ambil = db.scalar(select(func.max(VersiRekomendasi.dicek_pada)))
    return {
        "ringkasan": {"perlu_ditinjau": perlu, "sudah_diputuskan": putus, "total": len(items), "dicek_terakhir": _iso(ambil)},
        "objek": [_item(i) for i in items],
    }


@router.get("/objek/{objek_id}/diff")
def diff(objek_id: int, user: User = Depends(user_wajib), db: Session = Depends(get_db)):
    try:
        o = ambil_objek_untuk_user(db, user, objek_id)
    except AturanDilanggar as exc:
        raise _atur(exc) from exc
    baru = versi_terbaru(db, o.gunung_id)
    if baru is None:
        raise HTTPException(status_code=409, detail="Belum ada data rekomendasi untuk gunung ini")
    lama = versi_sebelumnya(db, baru)
    token = diff_kata(lama.rekomendasi, baru.rekomendasi) if lama else [{"k": "same", "t": baru.rekomendasi}]
    return {
        "objek": {"id": o.id, "nama": o.nama, "jenis_teks": JENIS[o.jenis], "gunung": o.gunung.nama},
        "lama": _ver(lama), "baru": _ver(baru), "token": token,
        "keputusan": _k(keputusan_terakhir(db, o.id, baru.id)),
    }


@router.post("/objek/{objek_id}/keputusan", status_code=201)
def keputusan(objek_id: int, body: KeputusanIn, request: Request, user: User = Depends(user_wajib), db: Session = Depends(get_db)):
    try:
        k = catat_keputusan(
            db, user, objek_id, body.tindakan, body.catatan, body.tampil_publik, request.app.state.settings.app_secret_key
        )
    except AturanDilanggar as exc:
        raise _atur(exc) from exc
    return _k(k)


@router.post("/objek", status_code=201)
def objek_baru(body: ObjekIn, request: Request, user: User = Depends(supervisor_wajib), db: Session = Depends(get_db)):
    try:
        o = daftarkan_objek(db, user, body.nama, body.jenis, body.gunung_id, request.app.state.settings.app_secret_key)
    except AturanDilanggar as exc:
        raise _atur(exc) from exc
    return {"id": o.id, "nama": o.nama, "jenis": o.jenis}


@router.get("/audit")
def audit(request: Request, limit: int = 200, user: User = Depends(user_wajib), db: Session = Depends(get_db)):
    import json

    limit = max(1, min(limit, 500))
    hasil = verifikasi_rantai(db, request.app.state.settings.app_secret_key)
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit))
    return {
        "rantai_valid": hasil.valid, "jumlah": hasil.jumlah, "baris_rusak": hasil.baris_rusak,
        "baris": [
            {
                "id": r.id, "waktu": _iso(r.waktu), "aktor": r.aktor, "aksi": r.aksi,
                "objek": r.objek_ref, "versi": r.versi_ref, "detail": json.loads(r.detail or "{}"),
            }
            for r in rows
        ],
    }


@router.post("/dev/maju")
async def dev_maju(request: Request, user: User = Depends(supervisor_wajib)):
    """Hanya mode mock: memajukan data simulasi satu langkah supaya alur perubahan bisa didemokan."""
    st = request.app.state
    if st.settings.magma_mode != "mock":
        raise HTTPException(status_code=404, detail="Tidak tersedia")
    langkah = st.mock_client.jumlah_langkah
    with st.session_factory() as db:
        from ..models import AppState

        row = db.get(AppState, "mock_step")
        sekarang = int(row.value) if row else 0
        if sekarang + 1 >= langkah:
            raise HTTPException(status_code=409, detail="Simulasi sudah di langkah terakhir")
        if row is None:
            db.add(AppState(key="mock_step", value=str(sekarang + 1)))
        else:
            row.value = str(sekarang + 1)
        db.commit()
    try:
        hasil = await asyncio.to_thread(jalankan_sekali, st.session_factory, st.client, st.guard, st.settings.app_secret_key)
    except MagmaRateLimited as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    return {"versi_baru": hasil.versi_baru, "tidak_berubah": hasil.tidak_berubah}
