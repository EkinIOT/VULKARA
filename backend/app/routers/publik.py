"""Halaman publik baca-saja (dokumen 5.5). Tanpa login, tanpa fungsi menulis, catatan internal tidak pernah ikut."""
from __future__ import annotations

import io
from urllib.parse import quote

import segno
from fastapi import APIRouter, Depends, HTTPException, Path
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import lahar as LH
from .. import layanan as L
from ..db import get_db, iso
from ..magma.ingest import versi_terbaru
from ..models import JENIS_OBJEK, TINDAKAN, Gunung, Keputusan, Objek
from ..runtime import rt

router = APIRouter(prefix="/api/publik", tags=["publik"])

KodeGunung = Path(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")


def _gunung(db: Session, kode: str) -> Gunung:
    g = db.scalar(select(Gunung).where(Gunung.kode == kode, Gunung.sumber == rt().settings.mode_data))
    if g is None:
        raise HTTPException(404, "Gunung tidak ditemukan")
    return g


@router.get("/gunung")
def daftar(db: Session = Depends(get_db)):
    s = rt().settings
    return {"meta": L.meta(db, s), "items": [L.gunung_ringkas(db, g, s) for g in L.daftar_gunung(db, s)]}


@router.get("/gunung/{kode}")
def detail(kode: str = KodeGunung, db: Session = Depends(get_db)):
    s = rt().settings
    g = _gunung(db, kode)
    v = versi_terbaru(db, g.id)
    versi = None
    if v:
        versi = L.versi_dict(v, s)
        versi.pop("id")

    # Keputusan terkini per objek yang ditandai supervisor untuk publik. Hanya keputusan terakhir objek itu
    # yang dipertimbangkan, agar keputusan lama tidak tampil seolah masih berlaku.
    keputusan_publik = []
    for o in db.scalars(select(Objek).where(Objek.gunung_id == g.id, Objek.aktif.is_(True)).order_by(Objek.nama)):
        k: Keputusan | None = L.keputusan_terakhir(db, o.id)
        if k is None or not k.tampil_publik:
            continue
        keputusan_publik.append(
            {
                "objek_nama": o.nama,
                "objek_jenis": o.jenis,
                "objek_jenis_label": JENIS_OBJEK[o.jenis],
                "tindakan": k.tindakan,
                "tindakan_label": TINDAKAN[k.tindakan],
                "diputuskan_at": iso(k.diputuskan_at),
                "versi_nomor": k.versi.nomor,
                "untuk_versi_terbaru": bool(v and k.versi_id == v.id),
            }
        )
    # Laporan VAR terakhir: periode resmi dan tautan ke halaman asli MAGMA untuk dicocokkan pembaca.
    lap = LH.laporan_dict(LH.laporan_terakhir(db, g.id))
    laporan = None
    if lap:
        laporan = {k: lap[k] for k in ("periode", "periode_akhir", "url_magma", "getaran_banjir", "sumber")}
    return {
        "meta": L.meta(db, s),
        "gunung": {"kode": g.kode, "nama": g.nama, "wilayah": g.wilayah},
        "versi": versi,
        "laporan_terakhir": laporan,
        "keputusan_publik": keputusan_publik,
        "label_keputusan": L.LABEL_KEPUTUSAN,
        "qr_url": f"/api/publik/gunung/{quote(g.kode)}/qr.svg",
    }


@router.get("/gunung/{kode}/qr.svg")
def qr(kode: str = KodeGunung, db: Session = Depends(get_db)):
    g = _gunung(db, kode)
    url = f"{rt().settings.public_base_url}/gunung.html?kode={quote(g.kode)}"
    buf = io.BytesIO()
    segno.make(url, error="m").save(buf, kind="svg", scale=8, border=2, xmldecl=False)
    return Response(
        buf.getvalue(), media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=3600"}
    )
