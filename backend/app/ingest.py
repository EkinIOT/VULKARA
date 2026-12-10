"""Fitur 1 dan 2: menarik snapshot, mendeteksi perubahan, dan membuat versi baru.
Objek yang belum punya keputusan pada versi terbaru otomatis masuk antrean tinjau."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from .audit import append_audit
from .magma_client import LEVEL_NAMA, Snapshot
from .models import Gunung, VersiRekomendasi, utcnow


def normalisasi_teks(teks: str) -> str:
    return "\n".join(line.rstrip() for line in teks.replace("\r\n", "\n").replace("\r", "\n").strip().split("\n"))


def hash_isi(level: int, rekomendasi: str) -> str:
    kanon = json.dumps({"level": level, "rekomendasi": normalisasi_teks(rekomendasi)}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(kanon.encode("utf-8")).hexdigest()


@dataclass
class HasilIngest:
    versi_baru: list[str] = field(default_factory=list)
    tidak_berubah: list[str] = field(default_factory=list)
    dilewati: list[str] = field(default_factory=list)


def ingest_snapshots(
    db: Session, snaps: list[Snapshot], *, secret: str, sumber: str, now: datetime | None = None
) -> HasilIngest:
    now = now or utcnow()
    hasil = HasilIngest()
    for s in snaps:
        if s.level not in LEVEL_NAMA or not s.kode or not s.rekomendasi.strip():
            hasil.dilewati.append(s.kode or "?")
            continue
        g = db.scalar(select(Gunung).where(Gunung.kode == s.kode))
        if g is None:
            g = Gunung(kode=s.kode, nama=s.nama, wilayah=s.wilayah)
            db.add(g)
            db.flush()
        else:
            g.nama, g.wilayah = s.nama, s.wilayah
        terakhir = db.scalar(
            select(VersiRekomendasi).where(VersiRekomendasi.gunung_id == g.id).order_by(VersiRekomendasi.nomor.desc()).limit(1)
        )
        h = hash_isi(s.level, s.rekomendasi)
        if terakhir is not None and terakhir.hash == h:
            terakhir.dicek_pada = now
            hasil.tidak_berubah.append(s.kode)
            continue
        nomor = 1 if terakhir is None else terakhir.nomor + 1
        v = VersiRekomendasi(
            gunung_id=g.id,
            nomor=nomor,
            level=s.level,
            level_nama=LEVEL_NAMA[s.level],
            rekomendasi=normalisasi_teks(s.rekomendasi),
            dipublikasikan_pada=s.dipublikasikan_pada,
            diambil_pada=now,
            dicek_pada=now,
            hash=h,
            sumber=sumber,
        )
        db.add(v)
        db.flush()
        append_audit(
            db,
            secret=secret,
            aksi="versi_baru",
            aktor="sistem",
            objek_ref=g.nama,
            versi_ref=f"v{nomor}",
            detail={
                "level_lama": terakhir.level if terakhir else None,
                "level_baru": s.level,
                "sumber": sumber,
            },
            waktu=now,
        )
        hasil.versi_baru.append(s.kode)
    db.commit()
    return hasil
