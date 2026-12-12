"""Masuk dan keluar dengan nomor HP + PIN (tanpa OTP SMS, agar tidak memakai layanan proprietary)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from .. import security as sec
from ..db import get_db
from ..models import Pengguna
from ..runtime import rt
from ..schemas import MasukIn

router = APIRouter(prefix="/api/auth", tags=["auth"])


def pengguna_dict(p: Pengguna) -> dict:
    return {"id": p.id, "nama": p.nama, "peran": p.peran, "gunung_kode": p.gunung_kode}


@router.post("/masuk")
def masuk(body: MasukIn, request: Request, response: Response, db: Session = Depends(get_db)):
    s = rt().settings
    kunci = [f"hp:{body.no_hp}", f"ip:{sec.ip_klien(request)}"]
    if sec.terlalu_banyak_gagal(db, kunci):
        raise HTTPException(429, "Terlalu banyak percobaan gagal. Coba lagi dalam 15 menit.")
    p = db.scalar(select(Pengguna).where(Pengguna.no_hp == body.no_hp, Pengguna.aktif.is_(True)))
    if p is None:
        sec.cek_pin_tiruan(body.pin)
        sec.catat_gagal(db, kunci)
        raise HTTPException(401, "Nomor HP atau PIN salah")
    if not sec.cek_pin(p.pin_hash, body.pin):
        sec.catat_gagal(db, kunci)
        raise HTTPException(401, "Nomor HP atau PIN salah")
    token = sec.buat_sesi(db, p, s.session_hours)
    response.set_cookie(
        sec.COOKIE_SESI,
        token,
        max_age=s.session_hours * 3600,
        httponly=True,
        secure=s.cookie_secure,
        samesite="strict",
        path="/",
    )
    audit.catat(db, "masuk", "pengguna", p.id, {"peran": p.peran}, aktor=p)
    return {"pengguna": pengguna_dict(p)}


@router.post("/keluar")
def keluar(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get(sec.COOKIE_SESI)
    if token:
        sec.hapus_sesi(db, token)
    response.delete_cookie(sec.COOKIE_SESI, path="/")
    return {"ok": True}


@router.get("/saya")
def saya(p: Pengguna = Depends(sec.pengguna_saat_ini)):
    return {"pengguna": pengguna_dict(p)}
