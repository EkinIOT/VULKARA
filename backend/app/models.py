"""Tabel data utama (dokumen Bab 10)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base, utcnow

JENIS_OBJEK = {
    "jalur": "Jalur pendakian",
    "desa": "Desa",
    "titik_kumpul": "Titik kumpul",
}

TINDAKAN = {
    "tidak_ada_perubahan": "Tidak ada perubahan",
    "dibatasi": "Dibatasi",
    "ditutup": "Ditutup",
    "perlu_info": "Perlu informasi tambahan",
    "tidak_terdampak": "Tidak terdampak",
}

PERAN = ("petugas", "supervisor")


class Gunung(Base):
    __tablename__ = "gunung"
    id: Mapped[int] = mapped_column(primary_key=True)
    kode: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    nama: Mapped[str] = mapped_column(String(200))
    wilayah: Mapped[str] = mapped_column(String(200), default="")
    sumber: Mapped[str] = mapped_column(String(16))  # live | simulasi
    dibuat_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    versi: Mapped[list[VersiRekomendasi]] = relationship(
        back_populates="gunung", order_by="VersiRekomendasi.nomor"
    )


class VersiRekomendasi(Base):
    __tablename__ = "versi_rekomendasi"
    __table_args__ = (UniqueConstraint("gunung_id", "nomor"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    gunung_id: Mapped[int] = mapped_column(ForeignKey("gunung.id"), index=True)
    nomor: Mapped[int] = mapped_column(Integer)
    level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    level_label: Mapped[str] = mapped_column(String(100))
    teks_rekomendasi: Mapped[str] = mapped_column(Text)
    hash_isi: Mapped[str] = mapped_column(String(64))
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    diambil_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # Terakhir dicek ke sumber dan isinya masih sama.
    dicek_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    sumber: Mapped[str] = mapped_column(String(16))
    data_mentah: Mapped[str] = mapped_column(Text, default="{}")

    gunung: Mapped[Gunung] = relationship(back_populates="versi")


class Objek(Base):
    __tablename__ = "objek"
    id: Mapped[int] = mapped_column(primary_key=True)
    gunung_id: Mapped[int] = mapped_column(ForeignKey("gunung.id"), index=True)
    jenis: Mapped[str] = mapped_column(String(20))
    nama: Mapped[str] = mapped_column(String(200))
    keterangan: Mapped[str] = mapped_column(Text, default="")
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    dibuat_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    dibuat_oleh_id: Mapped[int | None] = mapped_column(ForeignKey("pengguna.id"), nullable=True)

    gunung: Mapped[Gunung] = relationship()


class Pengguna(Base):
    __tablename__ = "pengguna"
    id: Mapped[int] = mapped_column(primary_key=True)
    nama: Mapped[str] = mapped_column(String(120))
    no_hp: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    pin_hash: Mapped[str] = mapped_column(String(255))
    peran: Mapped[str] = mapped_column(String(20))
    # Kode gunung dipisah koma; kosong berarti semua gunung.
    batas_gunung: Mapped[str] = mapped_column(Text, default="")
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    dibuat_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    @property
    def gunung_kode(self) -> list[str] | None:
        kode = [k.strip() for k in self.batas_gunung.split(",") if k.strip()]
        return kode or None

    def boleh_gunung(self, kode: str) -> bool:
        batas = self.gunung_kode
        return batas is None or kode in batas


class Keputusan(Base):
    __tablename__ = "keputusan"
    id: Mapped[int] = mapped_column(primary_key=True)
    objek_id: Mapped[int] = mapped_column(ForeignKey("objek.id"), index=True)
    versi_id: Mapped[int] = mapped_column(ForeignKey("versi_rekomendasi.id"), index=True)
    pengguna_id: Mapped[int] = mapped_column(ForeignKey("pengguna.id"))
    tindakan: Mapped[str] = mapped_column(String(32))
    catatan: Mapped[str] = mapped_column(Text)
    diputuskan_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    tampil_publik: Mapped[bool] = mapped_column(Boolean, default=False)
    publik_oleh_id: Mapped[int | None] = mapped_column(ForeignKey("pengguna.id"), nullable=True)
    publik_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    objek: Mapped[Objek] = relationship()
    versi: Mapped[VersiRekomendasi] = relationship()
    pengguna: Mapped[Pengguna] = relationship(foreign_keys=[pengguna_id])


class Sesi(Base):
    __tablename__ = "sesi"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    pengguna_id: Mapped[int] = mapped_column(ForeignKey("pengguna.id"), index=True)
    dibuat_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    kedaluwarsa_at: Mapped[datetime] = mapped_column(DateTime)

    pengguna: Mapped[Pengguna] = relationship()


class PercobaanMasuk(Base):
    """Kegagalan masuk, untuk pembatas 5 kegagalan per 15 menit per nomor HP dan per IP."""

    __tablename__ = "percobaan_masuk"
    id: Mapped[int] = mapped_column(primary_key=True)
    kunci: Mapped[str] = mapped_column(String(80), index=True)  # "hp:..." atau "ip:..."
    waktu: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    waktu: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    aktor_id: Mapped[int | None] = mapped_column(ForeignKey("pengguna.id"), nullable=True)
    aktor_nama: Mapped[str] = mapped_column(String(120))
    aksi: Mapped[str] = mapped_column(String(64))
    entitas: Mapped[str] = mapped_column(String(64))
    entitas_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    data_json: Mapped[str] = mapped_column(Text)
    hmac_sebelumnya: Mapped[str] = mapped_column(String(64))
    hmac: Mapped[str] = mapped_column(String(64))


class AppState(Base):
    __tablename__ = "app_state"
    kunci: Mapped[str] = mapped_column(String(64), primary_key=True)
    nilai: Mapped[str] = mapped_column(Text)
