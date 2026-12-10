"""Rekam jejak berantai: tiap baris memuat HMAC yang mengikat baris sebelumnya."""
from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AuditLog, utcnow

GENESIS = "0" * 64


def _canon(obj: dict) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _hitung(secret: str, *, waktu: datetime, aktor: str, aksi: str, objek: str, versi: str, detail: str, prev: str) -> str:
    body = {
        "waktu": waktu.astimezone(timezone.utc).isoformat(),
        "aktor": aktor,
        "aksi": aksi,
        "objek": objek,
        "versi": versi,
        "detail": detail,
        "prev": prev,
    }
    return hmac.new(secret.encode("utf-8"), _canon(body).encode("utf-8"), hashlib.sha256).hexdigest()


def append_audit(
    db: Session,
    *,
    secret: str,
    aksi: str,
    aktor: str,
    objek_ref: str = "",
    versi_ref: str = "",
    detail: dict | None = None,
    waktu: datetime | None = None,
) -> AuditLog:
    """Menambah satu baris. Pemanggil yang melakukan commit."""
    waktu = waktu or utcnow()
    terakhir = db.scalar(select(AuditLog).order_by(AuditLog.id.desc()).limit(1))
    prev = terakhir.hash if terakhir else GENESIS
    detail_json = _canon(detail or {})
    h = _hitung(
        secret, waktu=waktu, aktor=aktor, aksi=aksi, objek=objek_ref, versi=versi_ref, detail=detail_json, prev=prev
    )
    row = AuditLog(
        waktu=waktu,
        aktor=aktor,
        aksi=aksi,
        objek_ref=objek_ref,
        versi_ref=versi_ref,
        detail=detail_json,
        hash_prev=prev,
        hash=h,
    )
    db.add(row)
    db.flush()
    return row


@dataclass(frozen=True)
class HasilVerifikasi:
    valid: bool
    jumlah: int
    baris_rusak: int | None


def verifikasi_rantai(db: Session, secret: str) -> HasilVerifikasi:
    prev = GENESIS
    jumlah = 0
    for row in db.scalars(select(AuditLog).order_by(AuditLog.id)):
        jumlah += 1
        harapan = _hitung(
            secret,
            waktu=row.waktu,
            aktor=row.aktor,
            aksi=row.aksi,
            objek=row.objek_ref,
            versi=row.versi_ref,
            detail=row.detail,
            prev=prev,
        )
        if row.hash_prev != prev or not hmac.compare_digest(row.hash, harapan):
            return HasilVerifikasi(False, jumlah, row.id)
        prev = row.hash
    return HasilVerifikasi(True, jumlah, None)
