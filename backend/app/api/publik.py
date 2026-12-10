from __future__ import annotations

import io
from datetime import timedelta

import segno
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..deps import get_db
from ..models import Gunung, Keputusan, Objek, VersiRekomendasi, utcnow
from ..services import TINDAKAN, versi_terbaru

router = APIRouter(prefix="/api/publik")

SUMBER = "MAGMA Indonesia, PVMBG"
CATATAN = (
    "VULKARA bukan kanal peringatan resmi PVMBG. "
    "Tidak adanya perubahan status bukan berarti tidak ada bahaya."
)


def _iso(dt):
    return dt.isoformat() if dt else None


@router.get("/meta")
def meta(request: Request, db: Session = Depends(get_db)):
    st = request.app.state.settings
    diambil = db.scalar(select(func.max(VersiRekomendasi.diambil_pada)))
    dicek = db.scalar(select(func.max(VersiRekomendasi.dicek_pada)))
    terbit = db.scalar(select(func.max(VersiRekomendasi.dipublikasikan_pada)))
    return {
        "mode": st.magma_mode,
        "sumber": SUMBER,
        "catatan": CATATAN,
        "dipublikasikan_terakhir": _iso(terbit),
        "diambil_terakhir": _iso(diambil),
        "dicek_terakhir": _iso(dicek),
        "batas_usang_detik": st.cache_max_age_seconds,
    }


@router.get("/gunung")
def daftar_gunung(request: Request, db: Session = Depends(get_db)):
    st = request.app.state.settings
    now = utcnow()
    batas = timedelta(seconds=st.cache_max_age_seconds)
    hasil = []
    for g in db.scalars(select(Gunung).order_by(Gunung.nama)):
        v = versi_terbaru(db, g.id)
        if v is None:
            continue
        keputusan = []
        rows = db.execute(
            select(Keputusan, Objek)
            .join(Objek, Objek.id == Keputusan.objek_id)
            .where(Objek.gunung_id == g.id, Keputusan.versi_id == v.id, Keputusan.tampil_publik.is_(True))
            .order_by(Keputusan.id.desc())
        ).all()
        sudah = set()
        for k, o in rows:  # hanya keputusan terbaru per objek
            if o.id in sudah:
                continue
            sudah.add(o.id)
            keputusan.append(
                {"objek": o.nama, "tindakan": TINDAKAN[k.tindakan], "versi": f"v{v.nomor}", "waktu": _iso(k.dibuat_pada)}
            )
        hasil.append(
            {
                "id": g.id, "kode": g.kode, "nama": g.nama, "wilayah": g.wilayah,
                "level": v.level, "level_nama": v.level_nama, "versi": f"v{v.nomor}",
                "rekomendasi": v.rekomendasi,
                "dipublikasikan_pada": _iso(v.dipublikasikan_pada),
                "diambil_pada": _iso(v.diambil_pada),
                "dicek_pada": _iso(v.dicek_pada),
                "usang": (now - v.dicek_pada) > batas,
                "sumber_data": v.sumber,
                "keputusan_publik": keputusan,
            }
        )
    return hasil


@router.get("/qr.svg")
def qr(request: Request):
    base = request.app.state.settings.public_base_url or str(request.base_url)
    buf = io.BytesIO()
    segno.make(base, error="m").save(buf, kind="svg", scale=6, border=2, dark="#22292B", light="#FBFAF7")
    return Response(buf.getvalue(), media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=300"})
