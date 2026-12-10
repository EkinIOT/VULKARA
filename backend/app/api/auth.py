from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import append_audit
from ..deps import COOKIE, get_db, user_wajib
from ..models import User
from ..schemas import LoginIn
from ..security import DUMMY_HASH, buat_sesi, hapus_sesi, normalize_hp, verify_pin

router = APIRouter(prefix="/api")

GAGAL = "Nomor HP atau PIN salah"


@router.post("/auth/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    st = request.app.state
    ip = request.client.host if request.client else "?"
    try:
        hp = normalize_hp(body.nomor_hp)
    except ValueError:
        hp = ""
    kunci = [f"ip:{ip}", f"hp:{hp or body.nomor_hp[:24]}"]
    if any(st.pembatas.diblokir(k) for k in kunci):
        raise HTTPException(status_code=429, detail="Terlalu banyak percobaan. Coba lagi beberapa menit lagi.")
    user = db.scalar(select(User).where(User.nomor_hp == hp)) if hp else None
    ok = verify_pin(user.pin_hash if user else DUMMY_HASH, body.pin)
    if not (ok and user is not None and user.aktif):
        for k in kunci:
            st.pembatas.catat(k)
        raise HTTPException(status_code=401, detail=GAGAL)
    st.pembatas.reset(f"hp:{hp}")
    token = buat_sesi(db, user, st.settings.session_ttl_seconds)
    append_audit(db, secret=st.settings.app_secret_key, aksi="masuk", aktor=f"{user.nama} ({user.peran})")
    db.commit()
    response.set_cookie(
        COOKIE, token, max_age=st.settings.session_ttl_seconds, httponly=True,
        samesite="strict", secure=st.settings.cookie_secure, path="/",
    )
    return {"nama": user.nama, "peran": user.peran}


@router.post("/auth/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    hapus_sesi(db, request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(user_wajib)):
    return {"nama": user.nama, "peran": user.peran, "gunung_id": user.gunung_id}
