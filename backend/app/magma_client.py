"""Klien sumber data. Mode mock membaca fixture fiktif. Mode live belum diisi."""
from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Protocol

from .config import MIN_LOGIN_INTERVAL_SECONDS, MIN_POLL_SECONDS
from .models import utcnow

LEVEL_NAMA = {1: "Normal", 2: "Waspada", 3: "Siaga", 4: "Awas"}


class MagmaNotConfigured(RuntimeError):
    pass


class MagmaRateLimited(RuntimeError):
    pass


@dataclass(frozen=True)
class Snapshot:
    kode: str
    nama: str
    wilayah: str
    level: int
    rekomendasi: str
    dipublikasikan_pada: datetime | None


class MagmaClient(Protocol):
    sumber: str

    def fetch(self) -> list[Snapshot]: ...


class PollGuard:
    """Menegakkan batas aturan lomba: jeda antar panggilan >= 3 detik, login <= 1 per jam."""

    def __init__(self, min_poll: int = MIN_POLL_SECONDS, min_login: int = MIN_LOGIN_INTERVAL_SECONDS, clock=time.monotonic):
        self._min_poll = max(MIN_POLL_SECONDS, min_poll)
        self._min_login = max(MIN_LOGIN_INTERVAL_SECONDS, min_login)
        self._clock = clock
        self._last_poll: float | None = None
        self._last_login: float | None = None
        self._lock = threading.Lock()

    def before_poll(self) -> None:
        with self._lock:
            now = self._clock()
            if self._last_poll is not None and now - self._last_poll < self._min_poll:
                raise MagmaRateLimited("Panggilan MAGMA terlalu rapat (minimal 3 detik)")
            self._last_poll = now

    def may_login(self) -> bool:
        with self._lock:
            now = self._clock()
            if self._last_login is not None and now - self._last_login < self._min_login:
                return False
            self._last_login = now
            return True


class MockMagmaClient:
    sumber = "mock"

    def __init__(self, fixture: Path, get_step: Callable[[], int]):
        self._data = json.loads(Path(fixture).read_text(encoding="utf-8"))
        self._get_step = get_step

    @property
    def jumlah_langkah(self) -> int:
        return len(self._data["langkah"])

    def fetch(self) -> list[Snapshot]:
        langkah = self._data["langkah"]
        idx = max(0, min(self._get_step(), len(langkah) - 1))
        now = utcnow()
        out: list[Snapshot] = []
        for g in langkah[idx]["gunung"]:
            menit = g.get("dipublikasikan_menit_lalu")
            out.append(
                Snapshot(
                    kode=g["kode"],
                    nama=g["nama"],
                    wilayah=g.get("wilayah", ""),
                    level=int(g["level"]),
                    rekomendasi=g["rekomendasi"],
                    dipublikasikan_pada=(now - timedelta(minutes=menit)) if menit is not None else None,
                )
            )
        return out


class LiveMagmaClient:
    """Belum diimplementasikan. Dokumentasi API MAGMA baru diberikan setelah akses disetujui,
    jadi tidak ada alamat atau format yang ditebak di sini. [API-BELUM-TERVERIFIKASI]"""

    sumber = "live"

    def __init__(self, base_url: str, app_id: str, secret_key: str, guard: PollGuard):
        self._base_url = base_url
        self._app_id = app_id
        self._secret_key = secret_key
        self._guard = guard

    def fetch(self) -> list[Snapshot]:
        if not (self._base_url and self._app_id and self._secret_key):
            raise MagmaNotConfigured("MAGMA_BASE_URL, MAGMA_APP_ID, dan MAGMA_SECRET_KEY belum diisi")
        raise MagmaNotConfigured(
            "Klien MAGMA live belum diimplementasikan: menunggu dokumentasi API resmi [API-BELUM-TERVERIFIKASI]"
        )
