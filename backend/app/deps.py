from __future__ import annotations

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .models import User
from .security import user_dari_token

COOKIE = "vulkara_sesi"


def get_db(request: Request):
    with request.app.state.session_factory() as db:
        yield db


def user_opsional(request: Request, db: Session = Depends(get_db)) -> User | None:
    return user_dari_token(db, request.cookies.get(COOKIE))


def user_wajib(user: User | None = Depends(user_opsional)) -> User:
    if user is None:
        raise HTTPException(status_code=401, detail="Perlu masuk")
    return user


def supervisor_wajib(user: User = Depends(user_wajib)) -> User:
    if user.peran != "supervisor":
        raise HTTPException(status_code=403, detail="Hanya supervisor")
    return user
