"""PIN, sesi, dan pembatas percobaan masuk."""
from __future__ import annotations

import hashlib
import re
import secrets
import threading
import time
from datetime import datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .models import Sesi, User, utcnow

_ph = PasswordHasher()
# Hash pembanding supaya waktu respons sama untuk nomor yang tidak terdaftar.
DUMMY_HASH = _ph.hash("tidak-dipakai-000000")

PIN_FORMAT = re.compile(r"\d{6,12}")


def hash_pin(pin: str) -> str:
    if not PIN_FORMAT.fullmatch(pin):
        raise ValueError("PIN harus 6 sampai 12 angka")
    return _ph.hash(pin)


def verify_pin(hashed: str, pin: str) -> bool:
    try:
        return bool(_ph.verify(hashed, pin))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def normalize_hp(raw: str) -> str:
    """Mengubah 08xx, 628xx, atau +628xx menjadi +628xx. Menolak yang tidak valid."""
    digits = re.sub(r"[\s\-().]", "", raw or "")
    if digits.startswith("+"):
        digits = digits[1:]
    if not digits.isdigit():
        raise ValueError("Nomor HP tidak valid")
    if digits.startswith("0"):
        digits = "62" + digits[1:]
    if not digits.startswith("62") or not (10 <= len(digits) <= 15):
        raise ValueError("Nomor HP tidak valid")
    return "+" + digits


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def buat_sesi(db: Session, user: User, ttl_seconds: int, now: datetime | None = None) -> str:
    now = now or utcnow()
    db.execute(delete(Sesi).where(Sesi.kedaluwarsa <= now))
    token = secrets.token_urlsafe(32)
    db.add(
        Sesi(
            token_hash=_hash_token(token),
            user_id=user.id,
            dibuat_pada=now,
            kedaluwarsa=now + timedelta(seconds=ttl_seconds),
        )
    )
    db.commit()
    return token


def user_dari_token(db: Session, token: str | None, now: datetime | None = None) -> User | None:
    if not token:
        return None
    now = now or utcnow()
    sesi = db.scalar(select(Sesi).where(Sesi.token_hash == _hash_token(token)))
    if sesi is None or sesi.kedaluwarsa <= now:
        return None
    user = db.get(User, sesi.user_id)
    return user if user is not None and user.aktif else None


def hapus_sesi(db: Session, token: str | None) -> None:
    if not token:
        return
    db.execute(delete(Sesi).where(Sesi.token_hash == _hash_token(token)))
    db.commit()


class PembatasGagal:
    """Membatasi percobaan masuk yang gagal (di memori, per proses)."""

    def __init__(self, maks: int = 5, jendela_detik: int = 900, clock=time.monotonic):
        self._maks = maks
        self._jendela = jendela_detik
        self._clock = clock
        self._data: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _bersih(self, key: str) -> list[float]:
        batas = self._clock() - self._jendela
        kini = [t for t in self._data.get(key, []) if t > batas]
        self._data[key] = kini
        return kini

    def diblokir(self, key: str) -> bool:
        with self._lock:
            return len(self._bersih(key)) >= self._maks

    def catat(self, key: str) -> None:
        with self._lock:
            self._bersih(key).append(self._clock())

    def reset(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)
