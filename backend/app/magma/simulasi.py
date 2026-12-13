"""Skenario SIMULASI: gunung fiktif dan rangkaian rekomendasi fiktif buatan tim (dokumen T5).

Bukan data MAGMA. Hanya aktif bila VULKARA_MODE_DATA=simulasi, dan setiap layar menampilkan banner SIMULASI.
Teks ditulis tim untuk latihan; nama gunung dan sungai sengaja fiktif.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Any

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

# Bagian laporan VAR fiktif per langkah (untuk JendelaLahar). Teks diawali [SIMULASI] dan bukan data MAGMA.
LAPORAN_SIM: list[dict[str, tuple[str, list[str]]]] = [
    {"SIM-A": ("[SIMULASI] Cuaca cerah hingga berawan, angin lemah ke arah barat.",
               ["[SIMULASI] 14 kali gempa Hembusan dengan amplitudo 3-8 mm dan lama gempa 20-45 detik."])},
    {"SIM-A": ("[SIMULASI] Cuaca berawan hingga hujan, angin lemah ke arah tenggara.",
               ["[SIMULASI] 5 kali gempa Letusan/Erupsi dengan amplitudo 10-21 mm dan lama gempa 60-120 detik.",
                "[SIMULASI] 9 kali gempa Hembusan dengan amplitudo 3-6 mm dan lama gempa 25-40 detik."])},
    {"SIM-A": ("[SIMULASI] Cuaca hujan, angin lemah hingga sedang ke arah tenggara.",
               ["[SIMULASI] 1 kali gempa Getaran Banjir dengan amplitudo 38 mm dan lama gempa 5400 detik.",
                "[SIMULASI] 11 kali gempa Letusan/Erupsi dengan amplitudo 11-24 mm dan lama gempa 55-140 detik."])},
    {"SIM-A": ("[SIMULASI] Cuaca berawan hingga hujan, angin lemah ke arah barat.",
               ["[SIMULASI] 6 kali gempa Hembusan dengan amplitudo 2-5 mm dan lama gempa 20-35 detik."])},
]

# Kejadian letusan (VEN) fiktif per langkah.
LETUSAN_SIM: list[list[dict[str, Any]]] = [
    [],
    [{"uuid": "sim-ven-0001", "kode": "SIM-A", "waktu": datetime(2026, 12, 12, 6, 40), "waktu_lokal": "2026-12-12 13:40:00 WIB",
      "tingkat_aktivitas": "Level II (Waspada)",
      "deskripsi_visual": "[SIMULASI] Telah terjadi erupsi Gunung Contoh A dengan tinggi kolom abu teramati ± 800 m di atas "
                          "puncak, condong ke arah tenggara.", "url_magma": ""}],
    [{"uuid": "sim-ven-0002", "kode": "SIM-A", "waktu": datetime(2026, 12, 12, 9, 10), "waktu_lokal": "2026-12-12 16:10:00 WIB",
      "tingkat_aktivitas": "Level III (Siaga)",
      "deskripsi_visual": "[SIMULASI] Telah terjadi erupsi Gunung Contoh A dengan tinggi kolom abu teramati ± 1500 m di atas "
                          "puncak, condong ke arah tenggara.", "url_magma": ""}],
    [],
]

# Titik puncak fiktif Gunung Contoh A, hanya untuk menghitung jarak pada cek lokasi SIMULASI.
PUNCAK_SIM_A = (-7.2500, 110.2500)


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

    def ambil_letusan(self) -> list[dict[str, Any]]:
        with self._session_factory() as db:
            langkah = self.langkah(db)
        hasil: list[dict[str, Any]] = []
        for i in range(min(langkah, len(LETUSAN_SIM) - 1) + 1):
            hasil.extend(LETUSAN_SIM[i])
        return hasil

    def cek_lokasi(self, lat: float, lon: float) -> dict[str, Any]:
        """Tiruan Geohazard Location Awareness: jarak ke puncak fiktif menentukan KRB fiktif. DATA CONTOH."""
        km = math.hypot((lat - PUNCAK_SIM_A[0]) * 111.0, (lon - PUNCAK_SIM_A[1]) * 110.0)
        volcano = None
        if km <= 5:
            volcano = {"namobj": "GUNUNG CONTOH A (SIMULASI)", "indga": 3,
                       "remark": "[DATA CONTOH] sering terlanda awan panas, aliran lava, lontaran batu pijar, dan aliran lahar"}
        elif km <= 12:
            volcano = {"namobj": "GUNUNG CONTOH A (SIMULASI)", "indga": 2,
                       "remark": "[DATA CONTOH] berpotensi terlanda aliran awan panas, guguran batu pijar, dan aliran lahar"}
        advisory = None
        if 5 < km <= 15 and lon > PUNCAK_SIM_A[1]:
            advisory = {"namobj": "Pemodelan Lahar (SIMULASI)", "indga": 0,
                        "remark": "[DATA CONTOH] Pemodelan aliran lahar; survei deliniasi akurat masih berlangsung"}
        return {"provinsi": "PROVINSI FIKTIF BARAT", "kab_kota": "KABUPATEN CONTOH", "volcano": volcano,
                "volcano_advisory": advisory}

    def ambil_status(self) -> list[DataGunung]:
        with self._session_factory() as db:
            langkah = self.langkah(db)
        hasil = []
        for (kode, nama, wilayah) in (_A, _B):
            level, teks, waktu = _keadaan_pada(langkah)[kode]
            lap = None
            idx = min(langkah, len(LAPORAN_SIM) - 1)
            if kode in LAPORAN_SIM[idx]:
                klim, gempa = LAPORAN_SIM[idx][kode]
                akhir = waktu + timedelta(hours=6)
                lap = {
                    "noticenumber": f"SIM{langkah:02d}{kode}",
                    "tanggal": akhir.strftime("%Y-%m-%d"),
                    "periode": f"[SIMULASI] Laporan 6 Jam Aktivitas {nama}, langkah {langkah + 1}",
                    "periode_akhir": akhir.isoformat() + "Z",
                    "klimatologi": klim,
                    "gempa": gempa,
                    "url_magma": "",
                }
            hasil.append(
                DataGunung(
                    kode=kode,
                    nama=nama,
                    wilayah=wilayah,
                    level=level,
                    level_label=_LABEL[level],
                    teks_rekomendasi=teks,
                    published_at=waktu,
                    mentah={"simulasi": True, "langkah": langkah, "laporan": lap, "url_magma": ""},
                )
            )
        return hasil
