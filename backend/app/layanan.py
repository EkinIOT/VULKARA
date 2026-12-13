"""Logika antrean tinjau, keputusan, dan bentuk keluaran JSON (dipakai router publik dan petugas)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import state
from .config import Settings
from .db import iso, utcnow
from .magma.ingest import KUNCI_SUKSES, versi_terbaru
from .models import JENIS_OBJEK, TINDAKAN, Gunung, Keputusan, Objek, Pengguna, VersiRekomendasi

SUMBER = "MAGMA Indonesia, PVMBG"
DISCLAIMER = (
    "VULKARA bukan kanal peringatan resmi PVMBG. "
    "Tidak adanya perubahan status bukan berarti tidak ada bahaya."
)
LABEL_KEPUTUSAN = "Keputusan pengelola atau BPBD, bukan informasi PVMBG"


def meta(db: Session, s: Settings) -> dict[str, Any]:
    return {
        "sumber": SUMBER,
        "disclaimer": DISCLAIMER,
        "mode_data": s.mode_data,
        "simulasi": s.simulasi,
        "penarik_terakhir_sukses": state.get(db, KUNCI_SUKSES),
        "dihasilkan_pada": iso(utcnow()),
    }


def kedaluwarsa(v: VersiRekomendasi, s: Settings) -> bool:
    return utcnow() - v.dicek_at > timedelta(seconds=s.stale_after_seconds)


def daftar_gunung(db: Session, s: Settings) -> list[Gunung]:
    # Hanya gunung dari sumber yang sedang aktif (data simulasi tidak bercampur dengan data nyata).
    return list(db.scalars(select(Gunung).where(Gunung.sumber == s.mode_data).order_by(Gunung.nama)))


def gunung_ringkas(db: Session, g: Gunung, s: Settings) -> dict[str, Any]:
    v = versi_terbaru(db, g.id)
    return {
        "kode": g.kode,
        "nama": g.nama,
        "wilayah": g.wilayah,
        "level": v.level if v else None,
        "level_label": v.level_label if v else "Belum ada data",
        "published_at": iso(v.published_at) if v else None,
        "diperbarui_at": iso(v.dicek_at) if v else None,
        "kedaluwarsa": kedaluwarsa(v, s) if v else True,
    }


def versi_dict(v: VersiRekomendasi, s: Settings, teks: bool = True) -> dict[str, Any]:
    d = {
        "id": v.id,
        "nomor": v.nomor,
        "level": v.level,
        "level_label": v.level_label,
        "published_at": iso(v.published_at),
        "diambil_at": iso(v.diambil_at),
        "diperbarui_at": iso(v.dicek_at),
        "kedaluwarsa": kedaluwarsa(v, s),
    }
    if teks:
        d["teks_rekomendasi"] = v.teks_rekomendasi
    return d


def keputusan_dict(k: Keputusan, dengan_catatan: bool = True) -> dict[str, Any]:
    d = {
        "id": k.id,
        "tindakan": k.tindakan,
        "tindakan_label": TINDAKAN[k.tindakan],
        "versi_id": k.versi_id,
        "versi_nomor": k.versi.nomor,
        "diputuskan_at": iso(k.diputuskan_at),
        "oleh": k.pengguna.nama,
        "tampil_publik": k.tampil_publik,
    }
    if dengan_catatan:
        d["catatan"] = k.catatan
    return d


def keputusan_terakhir(db: Session, objek_id: int) -> Keputusan | None:
    return db.scalar(
        select(Keputusan).where(Keputusan.objek_id == objek_id).order_by(Keputusan.id.desc()).limit(1)
    )


@dataclass
class StatusObjek:
    objek: Objek
    versi_terbaru: VersiRekomendasi | None
    keputusan_terakhir: Keputusan | None

    @property
    def perlu_ditinjau(self) -> bool:
        if self.versi_terbaru is None:
            return False
        return self.keputusan_terakhir is None or self.keputusan_terakhir.versi_id != self.versi_terbaru.id


def objek_dict(st: StatusObjek) -> dict[str, Any]:
    o = st.objek
    return {
        "id": o.id,
        "nama": o.nama,
        "jenis": o.jenis,
        "jenis_label": JENIS_OBJEK[o.jenis],
        "keterangan": o.keterangan,
        "sungai": o.sungai or "",
        "lat": o.lat,
        "lon": o.lon,
        "gunung": {"kode": o.gunung.kode, "nama": o.gunung.nama},
        "perlu_ditinjau": st.perlu_ditinjau,
        "keputusan_terakhir": keputusan_dict(st.keputusan_terakhir, dengan_catatan=False)
        if st.keputusan_terakhir
        else None,
    }


def status_objek(db: Session, s: Settings, pengguna: Pengguna, gunung_kode: str | None = None) -> list[StatusObjek]:
    q = (
        select(Objek)
        .join(Gunung)
        .where(Objek.aktif.is_(True), Gunung.sumber == s.mode_data)
        .order_by(Gunung.nama, Objek.jenis, Objek.nama)
    )
    if gunung_kode:
        q = q.where(Gunung.kode == gunung_kode)
    hasil = []
    cache_versi: dict[int, VersiRekomendasi | None] = {}
    for o in db.scalars(q):
        if not pengguna.boleh_gunung(o.gunung.kode):
            continue
        if o.gunung_id not in cache_versi:
            cache_versi[o.gunung_id] = versi_terbaru(db, o.gunung_id)
        hasil.append(StatusObjek(o, cache_versi[o.gunung_id], keputusan_terakhir(db, o.id)))
    return hasil


def versi_pembanding(db: Session, st: StatusObjek) -> VersiRekomendasi | None:
    """Versi yang terakhir diputuskan untuk objek ini; bila belum pernah, versi sebelum versi terbaru."""
    if st.keputusan_terakhir is not None:
        return st.keputusan_terakhir.versi
    if st.versi_terbaru is None or st.versi_terbaru.nomor <= 1:
        return None
    return db.scalar(
        select(VersiRekomendasi).where(
            VersiRekomendasi.gunung_id == st.objek.gunung_id,
            VersiRekomendasi.nomor == st.versi_terbaru.nomor - 1,
        )
    )
