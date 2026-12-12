"""Skenario SIMULASI: gunung fiktif dan rangkaian rekomendasi fiktif buatan tim (dokumen T5).

Bukan data MAGMA. Hanya aktif bila VULKARA_MODE_DATA=simulasi, dan setiap layar menampilkan banner SIMULASI.
Teks ditulis tim untuk latihan; nama gunung dan sungai sengaja fiktif.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from .. import state
from ..db import new_session
from .client import DataGunung

_A = ("SIM-A", "Gunung Contoh A (SIMULASI)", "Provinsi Fiktif Barat")
_B = ("SIM-B", "Gunung Contoh B (SIMULASI)", "Provinsi Fiktif Timur")

_LABEL = {1: "Level I (Normal)", 2: "Level II (Waspada)", 3: "Level III (Siaga)", 4: "Level IV (Awas)"}

# Tiap langkah: {kode: (level, teks, waktu publikasi UTC)}
LANGKAH: list[dict[str, tuple[int, str, datetime]]] = [
    {
        "SIM-A": (
            2,
            "[SIMULASI] Masyarakat di sekitar Gunung Contoh A dan pengunjung/wisatawan tidak beraktivitas "
            "di dalam radius 3 km dari kawah puncak.\n"
            "Masyarakat agar tetap tenang dan mengikuti arahan pemerintah daerah.",
            datetime(2026, 12, 1, 1, 0),
        ),
        "SIM-B": (
            1,
            "[SIMULASI] Masyarakat dan pengunjung tidak mendekati kawah dalam radius 500 meter.",
            datetime(2026, 11, 20, 2, 0),
        ),
    },
    {
        "SIM-A": (
            2,
            "[SIMULASI] Masyarakat di sekitar Gunung Contoh A dan pengunjung/wisatawan tidak beraktivitas "
            "di dalam radius 4 km dari kawah puncak.\n"
            "Masyarakat yang bermukim di sepanjang aliran Kali Watu agar mewaspadai potensi lahar "
            "terutama saat hujan.\n"
            "Masyarakat agar tetap tenang dan mengikuti arahan pemerintah daerah.",
            datetime(2026, 12, 12, 7, 5),
        ),
    },
    {
        "SIM-A": (
            3,
            "[SIMULASI] Masyarakat di sekitar Gunung Contoh A dan pengunjung/wisatawan tidak beraktivitas "
            "di dalam radius 5 km dari kawah puncak, serta perluasan sektoral ke arah tenggara sejauh 7 km.\n"
            "Masyarakat yang bermukim di sepanjang aliran Kali Watu dan Kali Jernih agar mewaspadai potensi "
            "lahar terutama saat hujan.\n"
            "Masyarakat agar tetap tenang dan mengikuti arahan pemerintah daerah.",
            datetime(2026, 12, 12, 9, 30),
        ),
        "SIM-B": (
            2,
            "[SIMULASI] Masyarakat dan pengunjung tidak beraktivitas di dalam radius 2 km dari kawah.",
            datetime(2026, 12, 12, 9, 30),
        ),
    },
    {
        "SIM-A": (
            2,
            "[SIMULASI] Masyarakat di sekitar Gunung Contoh A dan pengunjung/wisatawan tidak beraktivitas "
            "di dalam radius 3 km dari kawah puncak.\n"
            "Masyarakat yang bermukim di sepanjang aliran Kali Watu agar mewaspadai potensi lahar "
            "terutama saat hujan.\n"
            "Masyarakat agar tetap tenang dan mengikuti arahan pemerintah daerah.",
            datetime(2026, 12, 13, 2, 0),
        ),
    },
]

KUNCI_LANGKAH = "simulasi_langkah"


def _keadaan_pada(langkah: int) -> dict[str, tuple[int, str, datetime]]:
    """Langkah bersifat kumulatif: gunung yang tidak disebut di sebuah langkah tetap seperti sebelumnya."""
    keadaan: dict[str, tuple[int, str, datetime]] = {}
    for i in range(min(langkah, len(LANGKAH) - 1) + 1):
        keadaan.update(LANGKAH[i])
    return keadaan


class SimulatedMagmaClient:
    sumber = "simulasi"

    def __init__(self, session_factory=new_session):
        self._session_factory = session_factory

    def langkah(self, db: Session) -> int:
        return int(state.get(db, KUNCI_LANGKAH, 0))

    def maju(self, db: Session) -> int:
        baru = min(self.langkah(db) + 1, len(LANGKAH) - 1)
        state.put(db, KUNCI_LANGKAH, baru)
        return baru

    def ambil_status(self) -> list[DataGunung]:
        with self._session_factory() as db:
            langkah = self.langkah(db)
        hasil = []
        for (kode, nama, wilayah) in (_A, _B):
            level, teks, waktu = _keadaan_pada(langkah)[kode]
            hasil.append(
                DataGunung(
                    kode=kode,
                    nama=nama,
                    wilayah=wilayah,
                    level=level,
                    level_label=_LABEL[level],
                    teks_rekomendasi=teks,
                    published_at=waktu,
                    mentah={"simulasi": True, "langkah": langkah},
                )
            )
        return hasil
