"""PollGuard: satu tempat yang menegakkan batas penggunaan API MAGMA (Ketentuan Teknis Bab 3).

- Jeda antarpermintaan ke MAGMA minimal 3 detik (lebih besar bila dikonfigurasi).
- Login paling banyak sekali per jam. Waktu login terakhir disimpan di basis data, sehingga restart server
  tidak membuka celah login berulang.
"""
from __future__ import annotations

import threading
import time
from datetime import timedelta

from sqlalchemy.orm import Session

from .. import state
from ..config import MIN_POLL_SECONDS
from ..db import utcnow

KUNCI_LOGIN = "magma_login_terakhir"
JEDA_LOGIN = timedelta(hours=1)


class BatasLoginTercapai(RuntimeError):
    pass


class PollGuard:
    def __init__(self, jeda_minimal_detik: float = MIN_POLL_SECONDS, sleep=time.sleep, clock=time.monotonic):
        self.jeda = max(float(MIN_POLL_SECONDS), jeda_minimal_detik)
        self._lock = threading.Lock()
        self._terakhir: float | None = None
        self._sleep = sleep
        self._clock = clock

    def tunggu_giliran(self) -> None:
        """Dipanggil tepat sebelum setiap permintaan HTTP ke MAGMA. Menunggu bila terlalu cepat."""
        with self._lock:
            if self._terakhir is not None:
                sisa = self.jeda - (self._clock() - self._terakhir)
                if sisa > 0:
                    self._sleep(sisa)
            self._terakhir = self._clock()

    @staticmethod
    def izinkan_login(db: Session) -> None:
        """Naikkan galat bila login terakhir kurang dari satu jam lalu. Catat waktu bila diizinkan."""
        terakhir = state.get(db, KUNCI_LOGIN)
        sekarang = utcnow()
        if terakhir:
            from datetime import datetime

            t = datetime.fromisoformat(terakhir)
            if sekarang - t < JEDA_LOGIN:
                raise BatasLoginTercapai(
                    f"Login MAGMA terakhir {t.isoformat()}Z; login berikutnya baru boleh setelah "
                    f"{(t + JEDA_LOGIN).isoformat()}Z"
                )
        state.put(db, KUNCI_LOGIN, sekarang.isoformat())
