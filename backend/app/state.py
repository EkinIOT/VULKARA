"""Penanda internal kecil di tabel app_state (misalnya langkah simulasi, waktu login MAGMA terakhir)."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from .models import AppState


def get(db: Session, kunci: str, default: Any = None) -> Any:
    row = db.get(AppState, kunci)
    return json.loads(row.nilai) if row else default


def put(db: Session, kunci: str, nilai: Any, commit: bool = True) -> None:
    row = db.get(AppState, kunci)
    data = json.dumps(nilai, ensure_ascii=False)
    if row:
        row.nilai = data
    else:
        db.add(AppState(kunci=kunci, nilai=data))
    if commit:
        db.commit()
