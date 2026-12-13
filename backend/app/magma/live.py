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
import re
import time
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
VEN_PATH = "/api/v2/volcano/ven"  # daftar kejadian letusan terbaru (halaman 1 = 15 kejadian terbaru)
LOKASI_PATH = "/api/public/geohazard/my-location"  # publik, tanpa token: KRB dan overlay pemodelan di satu titik

ZONA_JAM = {"WIB": 7, "WITA": 8, "WIT": 9}
# Contoh share.description: "Laporan 6 Jam Aktivitas Gunung Api Semeru. Tanggal 2026-12-13 pukul 06:00-12:00 WIB. https://..."
_POLA_PERIODE = re.compile(
    r"(Laporan\s+\d+\s+Jam.*?Tanggal\s+(\d{4}-\d{2}-\d{2})\s+pukul\s+(\d{2}):(\d{2})-(\d{2}):(\d{2})\s+(WIB|WITA|WIT))"
)


def periode_laporan(share_description: str | None) -> tuple[str, datetime | None]:
    """Kalimat periode laporan dari MAGMA (apa adanya) dan akhir periodenya dalam UTC.

    Untuk laporan 6 jam (gunung Level III/IV), noticenumber memuat jam AWAL periode (0600 = 06:00-12:00),
    sedangkan untuk laporan 24 jam memuat jam akhir (2400). Kalimat periode di share.description tidak ambigu,
    jadi akhir periode diambil dari sana."""
    if not share_description:
        return "", None
    m = _POLA_PERIODE.search(share_description)
    if not m:
        return "", None
    teks, tanggal, _h1, _m1, h2, m2, zona = m.groups()
    awal_hari = datetime.strptime(tanggal, "%Y-%m-%d")
    akhir_lokal = awal_hari + timedelta(hours=int(h2), minutes=int(m2))  # 24:00 → hari berikutnya 00:00
    tz = timezone(timedelta(hours=ZONA_JAM[zona]))
    return teks, akhir_lokal.replace(tzinfo=tz).astimezone(UTC).replace(tzinfo=None)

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
        item_var = var_per_kode.get(kode) or {}
        lap = item_var.get("laporan_terakhir") or {}
        share = item_var.get("share") or {}
        teks_periode, akhir_periode = periode_laporan(share.get("description"))
        waktu_terbit = akhir_periode or _waktu_laporan(lap.get("noticenumber"), lap.get("tanggal"), offset)
        gempa = (lap.get("gempa") or {}).get("deskripsi") or []
        hasil.append(
            DataGunung(
                kode=kode,
                nama=g["ga_nama_gapi"],
                wilayah=", ".join(x for x in (g.get("ga_kab_gapi"), g.get("ga_prov_gapi")) if x),
                level=level,
                level_label=LABEL_LEVEL.get(level, f"Level {level}"),
                teks_rekomendasi=lap.get("rekomendasi") or "",  # apa adanya; kosong bila belum ada laporan
                published_at=waktu_terbit,
                mentah={
                    "level_berlaku_sejak": (g.get("since") or {}).get("date"),
                    "zona_waktu": (g.get("since") or {}).get("timezone"),
                    "noticenumber": lap.get("noticenumber"),
                    "tanggal_laporan": lap.get("tanggal"),
                    "periode_laporan": teks_periode,
                    "url_magma": share.get("url") or "",
                    "koordinat": {"lat": g.get("ga_lat_gapi"), "lon": g.get("ga_lon_gapi")},
                    # Bagian laporan yang dipakai JendelaLahar; semua teks apa adanya.
                    "laporan": {
                        "noticenumber": lap.get("noticenumber") or "",
                        "tanggal": lap.get("tanggal") or "",
                        "periode": teks_periode,
                        "periode_akhir": iso(akhir_periode) if akhir_periode else None,
                        "klimatologi": (lap.get("klimatologi") or {}).get("deskripsi") or "",
                        "gempa": [str(x) for x in gempa if isinstance(x, str)],
                        "url_magma": share.get("url") or "",
                    }
                    if lap.get("noticenumber")
                    else None,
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
        self._tunda_hingga: float = 0.0  # monotonic; diisi saat MAGMA menjawab 429 (Retry-After)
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
        # Berkas token (hasil login terakhir) didahulukan; bila belum ada, pakai MAGMA_TOKEN dari lingkungan server.
        p = self._token_path()
        if p.is_file():
            isi = p.read_text(encoding="utf-8").strip()
            if isi:
                return isi
        return getattr(self.s, "magma_token_awal", "") or None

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
    def _cek_tunda(self) -> None:
        sisa = self._tunda_hingga - time.monotonic()
        if sisa > 0:
            raise RuntimeError(f"Menunggu Retry-After dari MAGMA ({int(sisa)} detik lagi); tidak mengirim permintaan")

    def _catat_429(self, r: httpx.Response) -> None:
        if r.status_code != 429:
            return
        try:
            detik = int(float(r.headers.get("Retry-After", "60")))
        except ValueError:
            detik = 60
        # Dokumentasi: jangan mengulang dalam loop; tunggu sampai jendela batas direset.
        self._tunda_hingga = time.monotonic() + max(detik, 3)

    def _get(self, path: str, params: dict | None = None, auth: bool = True) -> Any:
        self._cek_tunda()
        headers = {}
        if auth:
            token = self._token or self._login()
            headers["Authorization"] = f"Bearer {token}"
        self.guard.tunggu_giliran()
        r = self._http.get(path, params=params, headers=headers)
        if auth and r.status_code == 401:
            # Token tidak berlaku lagi. Login ulang hanya bila batas 1x/jam mengizinkan.
            self._token = None
            token = self._login()
            self.guard.tunggu_giliran()
            r = self._http.get(path, params=params, headers={"Authorization": f"Bearer {token}"})
        self._catat_429(r)
        if r.status_code != 200:
            raise RuntimeError(f"MAGMA {path}: HTTP {r.status_code} {r.text[:200]}")
        return r.json()

    def ambil_status(self) -> list[DataGunung]:
        # Dua permintaan per putaran (jeda >= 3 dtk oleh PollGuard); batas resmi 60/menit dan 5.000/hari.
        return gabungkan(self._get(DAFTAR_PATH), self._get(VAR_PATH))

    def ambil_letusan(self) -> list[dict[str, Any]]:
        """Halaman pertama Daftar Kejadian Letusan (VEN), dinormalkan tanpa mengubah isi teks."""
        return normalisasi_ven(self._get(VEN_PATH, params={"page": 1}).get("data") or [])

    def cek_lokasi(self, lat: float, lon: float) -> dict[str, Any]:
        """Geohazard Location Awareness (publik, tanpa token). Tetap lewat PollGuard."""
        data = self._get(LOKASI_PATH, params={"lat": f"{lat:.6f}", "lng": f"{lon:.6f}"}, auth=False)
        return potong_lokasi(data.get("data") or {})


def normalisasi_ven(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    hasil = []
    for it in items:
        if not it.get("id") or not it.get("code_ga"):
            continue
        waktu = None
        try:
            waktu = parse_waktu(it.get("iso_datetime"))
        except ValueError:
            waktu = None
        lokal = " ".join(x for x in (it.get("local_datetime") or "", it.get("time_zone") or "") if x)
        hasil.append(
            {
                "uuid": str(it["id"]),
                "kode": str(it["code_ga"]),
                "waktu": waktu,
                "waktu_lokal": lokal,
                "tingkat_aktivitas": it.get("tingkat_aktivitas") or "",
                "deskripsi_visual": (it.get("deskripsi") or {}).get("visual") or "",
                "url_magma": (it.get("share") or {}).get("url") or "",
            }
        )
    return hasil


def potong_lokasi(data: dict[str, Any]) -> dict[str, Any]:
    """Ambil bagian gunung api dari respons my-location, apa adanya. ID fitur peta dibuang (tidak bermakna)."""

    def ambil(obj, kunci):
        return {k: obj.get(k) for k in kunci} if isinstance(obj, dict) else None

    return {
        "provinsi": data.get("provinsi"),
        "kab_kota": data.get("kab_kota"),
        "volcano": ambil(data.get("volcano"), ("namobj", "indga", "remark")),
        "volcano_advisory": ambil(data.get("volcano_advisory"), ("namobj", "indga", "remark")),
    }
