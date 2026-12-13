"""Penarik data (dokumen 5.1): hash isi tiap gunung, buat versi baru hanya bila isinya berubah."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, state
from ..db import iso, new_session, utcnow
from ..models import Gunung, VersiRekomendasi
from .client import DataGunung, MagmaClient

log = logging.getLogger("vulkara.penarik")

KUNCI_SUKSES = "penarik_terakhir_sukses"
KUNCI_GALAT = "penarik_terakhir_galat"


def hash_isi(d: DataGunung) -> str:
    # Waktu terbit sengaja tidak ikut: MAGMA menerbitkan laporan harian meski isinya sama, dan itu bukan
    # perubahan rekomendasi yang perlu ditinjau ulang.
    isi = {
        "kode": d.kode,
        "level": d.level,
        "level_label": d.level_label,
        "teks_rekomendasi": d.teks_rekomendasi,
    }
    return hashlib.sha256(
        json.dumps(isi, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def versi_terbaru(db: Session, gunung_id: int) -> VersiRekomendasi | None:
    return db.scalar(
        select(VersiRekomendasi)
        .where(VersiRekomendasi.gunung_id == gunung_id)
        .order_by(VersiRekomendasi.nomor.desc())
        .limit(1)
    )


def simpan(db: Session, data: list[DataGunung], sumber: str, laporan_baru: list[int] | None = None) -> int:
    """Simpan hasil penarikan. Mengembalikan jumlah versi baru. ID laporan VAR yang baru (untuk JendelaLahar)
    ditambahkan ke `laporan_baru` bila diberikan."""
    from ..lahar import simpan_laporan

    sekarang = utcnow().replace(microsecond=0)
    baru = 0
    for d in data:
        g = db.scalar(select(Gunung).where(Gunung.kode == d.kode))
        if g is None:
            g = Gunung(kode=d.kode, nama=d.nama, wilayah=d.wilayah, sumber=sumber)
            db.add(g)
            db.flush()
        else:
            g.nama, g.wilayah = d.nama, d.wilayah
        lap = d.mentah.get("laporan") if isinstance(d.mentah, dict) else None
        if lap:
            row = simpan_laporan(db, g, lap, sumber)
            if row is not None and laporan_baru is not None:
                laporan_baru.append(row.id)
        h = hash_isi(d)
        akhir = versi_terbaru(db, g.id)
        if akhir is not None and akhir.hash_isi == h:
            akhir.dicek_at = sekarang
            akhir.published_at = d.published_at or akhir.published_at  # laporan terbaru yang menegaskan isi ini
            continue
        v = VersiRekomendasi(
            gunung_id=g.id,
            nomor=(akhir.nomor + 1) if akhir else 1,
            level=d.level,
            level_label=d.level_label,
            teks_rekomendasi=d.teks_rekomendasi,
            hash_isi=h,
            published_at=d.published_at,
            diambil_at=sekarang,
            dicek_at=sekarang,
            sumber=sumber,
            data_mentah=json.dumps(d.mentah, ensure_ascii=False, default=str),
        )
        db.add(v)
        db.flush()
        baru += 1
        audit.catat(
            db,
            "versi_baru",
            "versi_rekomendasi",
            v.id,
            {
                "gunung": g.kode,
                "nomor": v.nomor,
                "level_label": v.level_label,
                "hash_isi": h,
                "published_at": iso(v.published_at),
                "sumber": sumber,
            },
        )
    state.put(db, KUNCI_SUKSES, iso(sekarang), commit=False)
    db.commit()
    return baru


def tarik_sekali(client: MagmaClient, settings=None) -> int:
    """Satu putaran penarikan. Galat dicatat (bukan dilempar) agar penjadwal tetap jalan."""
    laporan_baru: list[int] = []
    try:
        data = client.ambil_status()
        with new_session() as db:
            n = simpan(db, data, client.sumber, laporan_baru)
        if n:
            log.info("Penarik: %d versi baru", n)
    except Exception as e:  # noqa: BLE001 - galat apa pun dicatat untuk layar status
        log.exception("Penarik gagal")
        with new_session() as db:
            state.put(db, KUNCI_GALAT, {"waktu": iso(utcnow()), "pesan": f"{type(e).__name__}: {e}"[:500]})
        return 0
    # JendelaLahar berjalan setelah status tersimpan dan tidak pernah menggagalkan penarikan status.
    try:
        from .. import lahar

        if settings is None:
            from ..runtime import rt

            settings = rt().settings
        with new_session() as db:
            hasil = lahar.putaran(db, settings, client, laporan_baru)
        if hasil.get("pemicu"):
            log.info("JendelaLahar: %d pemicu baru", hasil["pemicu"])
    except Exception:  # noqa: BLE001
        log.exception("JendelaLahar gagal")
    return n


@dataclass
class Penjadwal:
    client: MagmaClient
    interval_detik: int
    _task: asyncio.Task | None = None

    async def _loop(self) -> None:
        from ..runtime import rt

        while True:
            await asyncio.to_thread(tarik_sekali, self.client, rt().settings)
            await asyncio.sleep(self.interval_detik)

    def mulai(self) -> None:
        self._task = asyncio.create_task(self._loop())

    async def berhenti(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
