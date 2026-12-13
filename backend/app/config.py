"""Konfigurasi dari variabel lingkungan. Rahasia (Secret Key MAGMA, kunci HMAC) hanya dibaca dari sini."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
WEB_DIR = ROOT_DIR / "web"
DATA_DIR = BACKEND_DIR / "data"

MIN_POLL_SECONDS = 3  # Ketentuan Teknis 3.4: polling tidak boleh lebih cepat dari 3 detik.


def _load_dotenv(path: Path) -> None:
    """Pemuat .env minimal (tanpa dependensi). Nilai yang sudah ada di lingkungan tidak ditimpa."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key.strip(), value)


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "ya", "on"}


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name, "")
    return int(raw) if raw.strip() else default


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    env: str
    mode_data: str  # "live" | "simulasi"
    izinkan_simulasi: bool
    database_url: str
    audit_hmac_key: bytes
    magma_base_url: str
    magma_app_id: str
    magma_secret_key: str
    magma_token_file: Path
    poll_interval_seconds: int
    stale_after_seconds: int
    public_base_url: str
    allowed_origins: tuple[str, ...]
    cookie_secure: bool
    session_hours: int
    start_poller: bool
    extra: dict = field(default_factory=dict)
    # Token bearer awal dari variabel lingkungan server (opsional). Untuk hosting dengan disk sementara (mis. Render
    # free) yang sering mulai ulang: tanpa ini setiap mulai ulang harus login, padahal login dibatasi 1x/jam.
    magma_token_awal: str = ""
    # JendelaLahar. Prakiraan hujan berasal dari luar MAGMA, jadi nonaktif kecuali diaktifkan dengan sadar.
    lahar_hujan_sumber: str = "nonaktif"  # "nonaktif" | "bmkg" (mode simulasi selalu memakai DATA CONTOH)
    bmkg_base_url: str = "https://api.bmkg.go.id"
    lahar_hujan_interval_seconds: int = 1800

    @property
    def is_dev(self) -> bool:
        return self.env == "dev"

    @property
    def simulasi(self) -> bool:
        return self.mode_data == "simulasi"


def load_settings() -> Settings:
    _load_dotenv(ROOT_DIR / ".env")
    env = os.environ.get("VULKARA_ENV", "prod").strip().lower()
    if env not in {"dev", "prod", "test"}:
        raise ConfigError("VULKARA_ENV harus dev, prod, atau test")

    # Di luar dev, sumber bawaan adalah MAGMA live (dokumen 5.1).
    mode_default = "simulasi" if env in {"dev", "test"} else "live"
    mode_data = os.environ.get("VULKARA_MODE_DATA", mode_default).strip().lower()
    if mode_data not in {"live", "simulasi"}:
        raise ConfigError("VULKARA_MODE_DATA harus live atau simulasi")
    izinkan_simulasi = _bool("VULKARA_IZINKAN_SIMULASI", env in {"dev", "test"})
    if mode_data == "simulasi" and not izinkan_simulasi:
        raise ConfigError(
            "Mode simulasi di luar dev harus diaktifkan dengan sadar: set VULKARA_IZINKAN_SIMULASI=true"
        )

    hmac_key = os.environ.get("AUDIT_HMAC_KEY", "")
    if not hmac_key:
        if env in {"dev", "test"}:
            hmac_key = "dev-only-hmac-key-jangan-dipakai-di-produksi"
        else:
            raise ConfigError("AUDIT_HMAC_KEY wajib diisi (minimal 32 karakter acak)")
    if env == "prod" and len(hmac_key) < 32:
        raise ConfigError("AUDIT_HMAC_KEY minimal 32 karakter")

    magma_base_url = os.environ.get("MAGMA_BASE_URL", "").rstrip("/")
    app_id = os.environ.get("MAGMA_APP_ID", "")
    secret = os.environ.get("MAGMA_SECRET_KEY", "")
    if mode_data == "live" and not (magma_base_url and app_id and secret):
        raise ConfigError("Mode live membutuhkan MAGMA_BASE_URL, MAGMA_APP_ID, dan MAGMA_SECRET_KEY")

    poll = max(MIN_POLL_SECONDS, _int("POLL_INTERVAL_SECONDS", 600))
    stale = _int("STALE_AFTER_SECONDS", max(poll * 3, 1800))

    public_base_url = os.environ.get("PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    origins = os.environ.get("ALLOWED_ORIGINS", public_base_url)
    allowed = tuple(o.strip().rstrip("/") for o in origins.split(",") if o.strip())

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    # Data simulasi disimpan di berkas terpisah agar tidak tercampur dengan data nyata (dokumen T5).
    default_db = "vulkara-simulasi.db" if mode_data == "simulasi" else "vulkara.db"
    db_url = os.environ.get("DATABASE_URL", f"sqlite:///{DATA_DIR / default_db}")

    return Settings(
        env=env,
        mode_data=mode_data,
        izinkan_simulasi=izinkan_simulasi,
        database_url=db_url,
        audit_hmac_key=hmac_key.encode("utf-8"),
        magma_base_url=magma_base_url,
        magma_app_id=app_id,
        magma_secret_key=secret,
        magma_token_file=Path(os.environ.get("MAGMA_TOKEN_FILE", str(DATA_DIR / ".magma_token"))),
        poll_interval_seconds=poll,
        stale_after_seconds=stale,
        public_base_url=public_base_url,
        allowed_origins=allowed,
        cookie_secure=_bool("COOKIE_SECURE", public_base_url.startswith("https://")),
        session_hours=_int("SESSION_HOURS", 12),
        start_poller=_bool("VULKARA_START_POLLER", env != "test"),
        magma_token_awal=os.environ.get("MAGMA_TOKEN", "").strip(),
        lahar_hujan_sumber=_sumber_hujan(),
        bmkg_base_url=os.environ.get("BMKG_BASE_URL", "https://api.bmkg.go.id").rstrip("/"),
        lahar_hujan_interval_seconds=max(600, _int("LAHAR_HUJAN_INTERVAL_SECONDS", 1800)),
    )


def _sumber_hujan() -> str:
    nilai = os.environ.get("LAHAR_HUJAN_SUMBER", "nonaktif").strip().lower() or "nonaktif"
    if nilai not in {"nonaktif", "bmkg"}:
        raise ConfigError("LAHAR_HUJAN_SUMBER harus nonaktif atau bmkg")
    return nilai
