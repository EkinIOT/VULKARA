from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    DDL,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """Menyimpan waktu dalam UTC dan selalu mengembalikan waktu dengan zona (UTC)."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Waktu harus memuat zona waktu")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class Gunung(Base):
    __tablename__ = "gunung"

    id: Mapped[int] = mapped_column(primary_key=True)
    kode: Mapped[str] = mapped_column(String(64), unique=True)
    nama: Mapped[str] = mapped_column(String(120))
    wilayah: Mapped[str] = mapped_column(String(160), default="")


class VersiRekomendasi(Base):
    """Satu versi status dan teks rekomendasi dari MAGMA. Teks disimpan apa adanya."""

    __tablename__ = "versi_rekomendasi"
    __table_args__ = (UniqueConstraint("gunung_id", "nomor"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    gunung_id: Mapped[int] = mapped_column(ForeignKey("gunung.id"), index=True)
    nomor: Mapped[int] = mapped_column(Integer)
    level: Mapped[int] = mapped_column(Integer)
    level_nama: Mapped[str] = mapped_column(String(32))
    rekomendasi: Mapped[str] = mapped_column(Text)
    dipublikasikan_pada: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    diambil_pada: Mapped[datetime] = mapped_column(UTCDateTime)
    dicek_pada: Mapped[datetime] = mapped_column(UTCDateTime)  # terakhir dipastikan belum berubah
    hash: Mapped[str] = mapped_column(String(64))
    sumber: Mapped[str] = mapped_column(String(16))  # "mock" atau "live"

    gunung: Mapped[Gunung] = relationship()


class Objek(Base):
    """Jalur, desa, atau titik kumpul yang didaftarkan petugas pada satu gunung."""

    __tablename__ = "objek"
    __table_args__ = (UniqueConstraint("gunung_id", "nama"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nama: Mapped[str] = mapped_column(String(120))
    jenis: Mapped[str] = mapped_column(String(16))
    gunung_id: Mapped[int] = mapped_column(ForeignKey("gunung.id"), index=True)
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    dibuat_pada: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    gunung: Mapped[Gunung] = relationship()


class User(Base):
    __tablename__ = "pengguna"

    id: Mapped[int] = mapped_column(primary_key=True)
    nama: Mapped[str] = mapped_column(String(120))
    nomor_hp: Mapped[str] = mapped_column(String(20), unique=True)
    pin_hash: Mapped[str] = mapped_column(String(255))
    peran: Mapped[str] = mapped_column(String(16))  # "petugas" atau "supervisor"
    gunung_id: Mapped[int | None] = mapped_column(ForeignKey("gunung.id"), nullable=True)
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)


class Keputusan(Base):
    """Keputusan petugas untuk satu objek, terikat pada versi rekomendasi yang ditinjau."""

    __tablename__ = "keputusan"

    id: Mapped[int] = mapped_column(primary_key=True)
    objek_id: Mapped[int] = mapped_column(ForeignKey("objek.id"), index=True)
    versi_id: Mapped[int] = mapped_column(ForeignKey("versi_rekomendasi.id"))
    tindakan: Mapped[str] = mapped_column(String(32))
    catatan: Mapped[str] = mapped_column(Text)
    tampil_publik: Mapped[bool] = mapped_column(Boolean, default=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("pengguna.id"))
    dibuat_pada: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    objek: Mapped[Objek] = relationship()
    versi: Mapped[VersiRekomendasi] = relationship()
    user: Mapped[User] = relationship()


class Sesi(Base):
    __tablename__ = "sesi"

    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("pengguna.id"), index=True)
    dibuat_pada: Mapped[datetime] = mapped_column(UTCDateTime)
    kedaluwarsa: Mapped[datetime] = mapped_column(UTCDateTime)


class AuditLog(Base):
    """Catatan append-only. Tiap baris memuat HMAC yang mengikat baris sebelumnya."""

    __tablename__ = "audit_log"
    __table_args__ = (UniqueConstraint("hash_prev"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    waktu: Mapped[datetime] = mapped_column(UTCDateTime)
    aktor: Mapped[str] = mapped_column(String(160))
    aksi: Mapped[str] = mapped_column(String(32))
    objek_ref: Mapped[str] = mapped_column(String(160), default="")
    versi_ref: Mapped[str] = mapped_column(String(32), default="")
    detail: Mapped[str] = mapped_column(Text, default="{}")
    hash_prev: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


class AppState(Base):
    __tablename__ = "app_state"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")


# Audit hanya bisa ditambah: ditolak di tingkat ORM dan (SQLite) di tingkat basis data.
@event.listens_for(AuditLog, "before_update")
def _audit_tolak_update(mapper, connection, target):  # pragma: no cover - dicek lewat tes
    raise RuntimeError("audit_log hanya bisa ditambah")


@event.listens_for(AuditLog, "before_delete")
def _audit_tolak_hapus(mapper, connection, target):  # pragma: no cover - dicek lewat tes
    raise RuntimeError("audit_log hanya bisa ditambah")


event.listen(
    AuditLog.__table__,
    "after_create",
    DDL(
        "CREATE TRIGGER IF NOT EXISTS audit_log_no_update BEFORE UPDATE ON audit_log "
        "BEGIN SELECT RAISE(ABORT, 'audit_log hanya bisa ditambah'); END"
    ).execute_if(dialect="sqlite"),
)
event.listen(
    AuditLog.__table__,
    "after_create",
    DDL(
        "CREATE TRIGGER IF NOT EXISTS audit_log_no_delete BEFORE DELETE ON audit_log "
        "BEGIN SELECT RAISE(ABORT, 'audit_log hanya bisa ditambah'); END"
    ).execute_if(dialect="sqlite"),
)
