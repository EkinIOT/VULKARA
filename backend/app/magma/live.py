"""Klien MAGMA live.

Mekanisme yang diwajibkan aturan sudah lengkap di sini:
- login dengan App ID + Secret Key dari variabel lingkungan, paling banyak sekali per jam (PollGuard);
- token bearer disimpan di berkas server dengan izin 0600 dan dipakai ulang di setiap permintaan;
- semua permintaan lewat PollGuard (jeda >= 3 detik) dan hanya dari backend.

Hanya endpoint yang tercantum di dokumentasi resmi yang dipakai (Ketentuan Teknis 5.1).
"""
from __future__ import annotations

import logging
import os
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx

from .. import state
from ..config import Settings
from ..db import iso, new_session, utcnow
from .client import DataGunung
from .pollguard import KUNCI_LOGIN, PollGuard

log = logging.getLogger("vulkara.magma")
# httpx mencatat URL lengkap di level INFO, dan URL login memuat secret_key. Jangan pernah dicatat.
logging.getLogger("httpx").setLevel(logging.WARNING)


# ---------------------------------------------------------------------------------------------------------
# Spesifik API MAGMA, sesuai dokumentasi resmi "MAGMA - OPEN API v2" (Postman, documenter.getpostman.com/view/8106830/2sBY4Mu1rW).
# MAGMA_BASE_URL = https://vsi.esdm.go.id/data
# ---------------------------------------------------------------------------------------------------------
KUNCI_HASIL_LOGIN = "magma_login_hasil"
LOGIN_PATH = "/api/login/stakeholder"  # POST, app_id & secret_key sebagai query param; respons {"token", ...}
DAFTAR_PATH = "/api/v2/volcano/list"  # status resmi tiap gunung (ga_status) + tanggal berlaku + wilayah
VAR_PATH = "/api/v2/volcano/var"  # laporan aktivitas terakhir tiap gunung, memuat teks rekomendasi

# Label resmi per tingkat, sesuai dokumentasi (latest[].status pada endpoint Tingkat Aktivitas).
LABEL_LEVEL = {1: "Level I (Normal)", 2: "Level II (Waspada)", 3: "Level III (Siaga)", 4: "Level IV (Awas)"}


def _waktu_laporan(noticenumber: str | None, tanggal: str | None, utc_offset_jam: int) -> datetime | None:
    """Akhir periode laporan VAR dalam UTC. noticenumber = YYYYMMDD + HHMM akhir periode (2400 = akhir hari),
    dalam waktu setempat gunung. Bila tidak terbaca, pakai tanggal laporan pukul 00.00 setempat."""
    tz = timezone(timedelta(hours=utc_offset_jam))
    if noticenumber and len(noticenumber) == 12 and noticenumber.isdigit():
        hari = datetime.strptime(noticenumber[:8], "%Y%m%d")
        jam, menit = int(noticenumber[8:10]), int(noticenumber[10:])
        lokal = hari + timedelta(hours=jam, minutes=menit)
        return lokal.replace(tzinfo=tz).astimezone(UTC).replace(tzinfo=None)
    if tanggal:
        return datetime.strptime(tanggal, "%Y-%m-%d").replace(tzinfo=tz).astimezone(UTC).replace(tzinfo=None)
    return None


def gabungkan(daftar: list[dict[str, Any]], var: list[dict[str, Any]]) -> list[DataGunung]:
    """Status dari Daftar Gunung Api Aktif (sumber tingkat aktivitas), teks rekomendasi dari laporan VAR terakhir.
    Tingkat diambil dari daftar, bukan dari VAR, karena VAR bisa terbit sebelum perubahan tingkat."""
    var_per_kode = {v["gunung_api"]["code"]: v for v in var if v.get("gunung_api", {}).get("code")}
    hasil = []
    for g in daftar:
        kode = g["ga_code"]
        level = g.get("ga_status")
        offset = int((g.get("since") or {}).get("timezone_type") or 7)
        lap = (var_per_kode.get(kode) or {}).get("laporan_terakhir") or {}
        hasil.append(
            DataGunung(
                kode=kode,
                nama=g["ga_nama_gapi"],
                wilayah=", ".join(x for x in (g.get("ga_kab_gapi"), g.get("ga_prov_gapi")) if x),
                level=level,
                level_label=LABEL_LEVEL.get(level, f"Level {level}"),
                teks_rekomendasi=lap.get("rekomendasi") or "",  # apa adanya; kosong bila belum ada laporan
                published_at=_waktu_laporan(lap.get("noticenumber"), lap.get("tanggal"), offset),
                mentah={
                    "level_berlaku_sejak": (g.get("since") or {}).get("date"),
                    "zona_waktu": (g.get("since") or {}).get("timezone"),
                    "noticenumber": lap.get("noticenumber"),
                    "tanggal_laporan": lap.get("tanggal"),
                },
            )
        )
    return hasil


# ---------------------------------------------------------------------------------------------------------


def parse_waktu(nilai: str | None, zona_default: str = "+07:00") -> datetime | None:
    """Ubah teks waktu dari sumber menjadi UTC tanpa tzinfo. Waktu tanpa zona dianggap WIB."""
    if not nilai:
        return None
    teks = nilai.strip().replace(" ", "T", 1)
    if teks.endswith("Z"):
        teks = teks[:-1] + "+00:00"
    dt = datetime.fromisoformat(teks)
    if dt.tzinfo is None:
        dt = datetime.fromisoformat(teks + zona_default)
    return dt.astimezone(UTC).replace(tzinfo=None)


class LiveMagmaClient:
    sumber = "live"

    def __init__(self, settings: Settings, guard: PollGuard, session_factory=new_session, transport=None):
        self.s = settings
        self.guard = guard
        self._session_factory = session_factory
        self._token: str | None = self._baca_token()
        self._http = httpx.Client(
            base_url=settings.magma_base_url,
            timeout=httpx.Timeout(20.0, connect=10.0),
            headers={"Accept": "application/json", "User-Agent": "VULKARA/0.1 (hackathon)"},
            transport=transport,
        )

    # --- token ---------------------------------------------------------------------------------------
    def _token_path(self) -> Path:
        return self.s.magma_token_file

    def _baca_token(self) -> str | None:
        p = self._token_path()
        return p.read_text(encoding="utf-8").strip() or None if p.is_file() else None

    def _simpan_token(self, token: str) -> None:
        p = self._token_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(token)
        os.chmod(p, 0o600)

    def _login(self) -> str:
        with self._session_factory() as db:
            sebelumnya = state.get(db, KUNCI_LOGIN)
            PollGuard.izinkan_login(db)  # naikkan galat bila < 1 jam sejak login terakhir
        self.guard.tunggu_giliran()
        try:
            r = self._http.post(
                LOGIN_PATH, params={"app_id": self.s.magma_app_id, "secret_key": self.s.magma_secret_key}
            )
            if r.status_code != 200:
                # Jangan sertakan URL (memuat secret_key) di pesan galat.
                raise RuntimeError(f"Login MAGMA gagal: HTTP {r.status_code} {r.text[:200]}")
            token = r.json()["token"]
            self._simpan_token(token)
            hasil = "berhasil"
        except httpx.ConnectError as e:
            # Gagal DNS/koneksi/TLS: permintaan tidak pernah sampai ke MAGMA, jadi tidak dihitung sebagai login.
            with self._session_factory() as db:
                state.put(db, KUNCI_LOGIN, sebelumnya)
            hasil = f"tidak terhubung ke MAGMA (bukan login): {e}"[:300]
            raise
        except Exception as e:
            hasil = f"{type(e).__name__}: {str(e)[:300]}"
            raise
        finally:
            # Hasil login disimpan agar tidak hilang bila keluaran terminal tidak terbaca (login hanya 1x/jam).
            with self._session_factory() as db:
                state.put(db, KUNCI_HASIL_LOGIN, {"waktu": iso(utcnow()), "hasil": hasil})
        self._token = token
        log.info("Login MAGMA berhasil; token disimpan di server")
        return token

    # --- data ----------------------------------------------------------------------------------------
    def _get(self, path: str) -> Any:
        token = self._token or self._login()
        self.guard.tunggu_giliran()
        r = self._http.get(path, headers={"Authorization": f"Bearer {token}"})
        if r.status_code == 401:
            # Token tidak berlaku lagi. Login ulang hanya bila batas 1x/jam mengizinkan.
            self._token = None
            token = self._login()
            self.guard.tunggu_giliran()
            r = self._http.get(path, headers={"Authorization": f"Bearer {token}"})
        if r.status_code != 200:
            raise RuntimeError(f"MAGMA {path}: HTTP {r.status_code} {r.text[:200]}")
        return r.json()

    def ambil_status(self) -> list[DataGunung]:
        # Dua permintaan per putaran (jeda >= 3 dtk oleh PollGuard); batas resmi 60/menit dan 5.000/hari.
        return gabungkan(self._get(DAFTAR_PATH), self._get(VAR_PATH))
