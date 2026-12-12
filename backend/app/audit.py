"""Rekam jejak append-only berantai HMAC (dokumen 5.4).

Tiap baris menyimpan HMAC-SHA256 atas isi baris itu ditambah HMAC baris sebelumnya. Mengubah satu baris
(atau menghapusnya) memutus rantai dan terdeteksi oleh `verifikasi_rantai`. Basis data juga menolak UPDATE dan
DELETE lewat trigger (lihat db.create_all). Log tidak memuat data pribadi warga atau pendaki.
"""
from __future__ import annotations

import hashlib
import hmac as hmac_lib
import json
import threading
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import iso, utcnow
from .models import AuditLog, Pengguna

GENESIS = "0" * 64
_lock = threading.Lock()
_key: bytes = b""


def set_key(key: bytes) -> None:
    global _key
    _key = key


def _canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _hitung_hmac(prev: str, row: AuditLog) -> str:
    payload = _canonical(
        {
            "prev": prev,
            "waktu": iso(row.waktu),
            "aktor_id": row.aktor_id,
            "aktor_nama": row.aktor_nama,
            "aksi": row.aksi,
            "entitas": row.entitas,
            "entitas_id": row.entitas_id,
            "data": row.data_json,
        }
    )
    assert _key, "kunci HMAC audit belum diset"
    return hmac_lib.new(_key, payload.encode("utf-8"), hashlib.sha256).hexdigest()


def catat(
    db: Session,
    aksi: str,
    entitas: str,
    entitas_id: int | None,
    data: dict[str, Any],
    aktor: Pengguna | None = None,
) -> AuditLog:
    """Tambahkan satu baris dan commit. Dipanggil di akhir transaksi yang mengubah data."""
    with _lock:
        prev = db.scalar(select(AuditLog.hmac).order_by(AuditLog.id.desc()).limit(1)) or GENESIS
        row = AuditLog(
            waktu=utcnow().replace(microsecond=0),
            aktor_id=aktor.id if aktor else None,
            aktor_nama=aktor.nama if aktor else "sistem",
            aksi=aksi,
            entitas=entitas,
            entitas_id=entitas_id,
            data_json=_canonical(data),
            hmac_sebelumnya=prev,
        )
        row.hmac = _hitung_hmac(prev, row)
        db.add(row)
        db.commit()
        return row


@dataclass
class HasilVerifikasi:
    utuh: bool
    jumlah_baris: int
    baris_rusak: int | None
    alasan: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "utuh": self.utuh,
            "jumlah_baris": self.jumlah_baris,
            "baris_rusak": self.baris_rusak,
            "alasan": self.alasan,
        }


def verifikasi_rantai(db: Session) -> HasilVerifikasi:
    prev = GENESIS
    n = 0
    for row in db.scalars(select(AuditLog).order_by(AuditLog.id)):
        n += 1
        if row.hmac_sebelumnya != prev:
            return HasilVerifikasi(False, n, row.id, "rantai terputus (baris hilang atau disisipkan)")
        if not hmac_lib.compare_digest(_hitung_hmac(prev, row), row.hmac):
            return HasilVerifikasi(False, n, row.id, "isi baris tidak cocok dengan tanda HMAC")
        prev = row.hmac
    return HasilVerifikasi(True, n, None)
