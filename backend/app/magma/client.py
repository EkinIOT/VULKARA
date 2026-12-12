"""Klien sumber data. Semua klien mengembalikan bentuk yang sama (`DataGunung`) agar sisa sistem tidak peduli
apakah data datang dari MAGMA live atau dari skenario simulasi berlabel."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol


@dataclass(frozen=True)
class DataGunung:
    kode: str
    nama: str
    wilayah: str
    level: int | None
    level_label: str  # teks status dari sumber, ditampilkan apa adanya
    teks_rekomendasi: str  # teks asli PVMBG, tidak diubah
    published_at: datetime | None  # UTC tanpa tzinfo
    mentah: dict[str, Any] = field(default_factory=dict, compare=False)


class MagmaClient(Protocol):
    sumber: str  # "live" | "simulasi"

    def ambil_status(self) -> list[DataGunung]: ...
