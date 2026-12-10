"""Penarikan berkala di latar belakang. Memakai satu loop asyncio di dalam lifespan FastAPI."""
from __future__ import annotations

import asyncio
import logging

from .ingest import HasilIngest, ingest_snapshots
from .magma_client import MagmaClient, MagmaNotConfigured, MagmaRateLimited, PollGuard

log = logging.getLogger("vulkara.ingest")


def jalankan_sekali(session_factory, client: MagmaClient, guard: PollGuard, secret: str) -> HasilIngest:
    """Satu siklus tarik data. Selalu lewat PollGuard sehingga batas 3 detik berlaku untuk semua pemanggil."""
    guard.before_poll()
    snaps = client.fetch()
    with session_factory() as db:
        return ingest_snapshots(db, snaps, secret=secret, sumber=client.sumber)


async def loop_berkala(session_factory, client: MagmaClient, guard: PollGuard, secret: str, interval: int) -> None:
    gagal_beruntun = 0
    while True:
        try:
            hasil = await asyncio.to_thread(jalankan_sekali, session_factory, client, guard, secret)
            gagal_beruntun = 0
            if hasil.versi_baru:
                log.info("Versi baru: %s", ", ".join(hasil.versi_baru))
        except MagmaNotConfigured as exc:
            log.warning("Penarikan dilewati: %s", exc)
            gagal_beruntun += 1
        except MagmaRateLimited as exc:
            log.warning("%s", exc)
        except Exception:  # noqa: BLE001 - loop tidak boleh mati karena satu kegagalan
            log.exception("Penarikan gagal")
            gagal_beruntun += 1
        await asyncio.sleep(min(interval * (2 ** min(gagal_beruntun, 4)), 3600))
