"""Login, sesi, pembatas percobaan, header keamanan, dan pemeriksaan Origin (dokumen 5.6)."""
from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from .db import get_db, utcnow
from .models import Keputusan, Pengguna, PercobaanMasuk, Sesi  # noqa: F401

COOKIE_SESI = "vk_sesi"
BATAS_GAGAL = 5
JENDELA_GAGAL = timedelta(minutes=15)

_ph = PasswordHasher()  # Argon2id
# Hash tiruan agar waktu respons untuk nomor tak dikenal mirip dengan nomor dikenal.
_HASH_TIRUAN = _ph.hash("pin-tiruan-untuk-waktu-konstan")


def hash_pin(pin: str) -> str:
    return _ph.hash(pin)


def cek_pin(pin_hash: str, pin: str) -> bool:
    try:
        return _ph.verify(pin_hash, pin)
    except (VerificationError, InvalidHashError):
        return False


def cek_pin_tiruan(pin: str) -> None:
    cek_pin(_HASH_TIRUAN, pin)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def buat_sesi(db: Session, pengguna: Pengguna, jam: int) -> str:
    token = secrets.token_urlsafe(32)
    db.add(
        Sesi(
            token_hash=hash_token(token),
            pengguna_id=pengguna.id,
            kedaluwarsa_at=utcnow() + timedelta(hours=jam),
        )
    )
    db.commit()
    return token


def hapus_sesi(db: Session, token: str) -> None:
    db.execute(delete(Sesi).where(Sesi.token_hash == hash_token(token)))
    db.commit()


# --- pembatas percobaan --------------------------------------------------------------------------------
def terlalu_banyak_gagal(db: Session, kunci: list[str]) -> bool:
    batas_waktu = utcnow() - JENDELA_GAGAL
    for k in kunci:
        n = db.scalar(
            select(func.count()).select_from(PercobaanMasuk).where(
                PercobaanMasuk.kunci == k, PercobaanMasuk.waktu >= batas_waktu
            )
        )
        if (n or 0) >= BATAS_GAGAL:
            return True
    return False


def catat_gagal(db: Session, kunci: list[str]) -> None:
    for k in kunci:
        db.add(PercobaanMasuk(kunci=k))
    # Bersihkan catatan lama.
    db.execute(delete(PercobaanMasuk).where(PercobaanMasuk.waktu < utcnow() - JENDELA_GAGAL * 4))
    db.commit()


def ip_klien(request: Request) -> str:
    # Tidak mempercayai X-Forwarded-For secara bawaan. Di balik proxy, jalankan uvicorn dengan
    # --proxy-headers --forwarded-allow-ips=<ip proxy> agar request.client berisi IP asli.
    return request.client.host if request.client else "tidak-diketahui"


# --- dependensi FastAPI --------------------------------------------------------------------------------
def pengguna_saat_ini(request: Request, db: Session = Depends(get_db)) -> Pengguna:
    token = request.cookies.get(COOKIE_SESI)
    if not token:
        raise HTTPException(401, "Belum masuk")
    sesi = db.scalar(select(Sesi).where(Sesi.token_hash == hash_token(token)))
    if sesi is None or sesi.kedaluwarsa_at < utcnow() or not sesi.pengguna.aktif:
        raise HTTPException(401, "Sesi berakhir, silakan masuk lagi")
    return sesi.pengguna


def wajib_supervisor(pengguna: Pengguna = Depends(pengguna_saat_ini)) -> Pengguna:
    if pengguna.peran != "supervisor":
        raise HTTPException(403, "Hanya supervisor")
    return pengguna


# --- middleware ----------------------------------------------------------------------------------------
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; "
    "frame-ancestors 'none'; form-action 'self'"
)


class HeaderKeamanan(BaseHTTPMiddleware):
    def __init__(self, app, hsts: bool):
        super().__init__(app)
        self.hsts = hsts

    async def dispatch(self, request, call_next):
        resp = await call_next(request)
        h = resp.headers
        h["Content-Security-Policy"] = CSP
        h["X-Content-Type-Options"] = "nosniff"
        h["X-Frame-Options"] = "DENY"
        h["Referrer-Policy"] = "no-referrer"
        h["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
        h["Cross-Origin-Opener-Policy"] = "same-origin"
        if request.url.path.startswith("/api/"):
            h.setdefault("Cache-Control", "no-store")
        if self.hsts:
            h["Strict-Transport-Security"] = "max-age=31536000"
        return resp


class CekOrigin(BaseHTTPMiddleware):
    """Tolak permintaan pengubah data yang Origin-nya bukan dari situs ini (lapisan anti-CSRF tambahan
    selain cookie SameSite=Strict)."""

    def __init__(self, app, allowed: tuple[str, ...]):
        super().__init__(app)
        self.allowed = set(allowed)

    async def dispatch(self, request, call_next):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("origin")
            sendiri = f"{request.url.scheme}://{request.url.netloc}"
            if origin is None or (origin.rstrip("/") not in self.allowed and origin.rstrip("/") != sendiri):
                return JSONResponse({"detail": "Origin tidak diizinkan"}, status_code=403)
        return await call_next(request)
