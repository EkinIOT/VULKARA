"""Konfigurasi dari variabel lingkungan. Tidak ada rahasia yang ditulis di kode."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent

# Batas dari aturan lomba.
MIN_POLL_SECONDS = 3  # tidak ada polling di bawah 3 detik
MIN_LOGIN_INTERVAL_SECONDS = 3600  # login API MAGMA paling banyak sekali per jam


@dataclass(frozen=True)
class Settings:
    env: str
    database_url: str
    app_secret_key: str
    magma_mode: str  # "mock" atau "live"
    magma_base_url: str
    magma_app_id: str
    magma_secret_key: str
    magma_login_min_interval_seconds: int
    magma_poll_interval_seconds: int
    cache_max_age_seconds: int
    auto_ingest: bool
    cookie_secure: bool
    session_ttl_seconds: int
    public_base_url: str
    web_dir: Path
    mock_fixture: Path

    @property
    def is_dev(self) -> bool:
        return self.env == "dev"


def _load_dotenv(path: Path) -> None:
    """Pembaca .env sederhana. Nilai yang sudah ada di lingkungan tidak ditimpa."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} harus berupa bilangan bulat") from exc


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "ya", "yes", "on"}


def load_settings() -> Settings:
    _load_dotenv(REPO_DIR / ".env")
    _load_dotenv(BACKEND_DIR / ".env")

    env = os.environ.get("APP_ENV", "dev").strip() or "dev"
    secret = os.environ.get("APP_SECRET_KEY", "").strip()
    if not secret:
        if env != "dev":
            raise RuntimeError("APP_SECRET_KEY wajib diisi di luar APP_ENV=dev")
        secret = "dev-only-bukan-rahasia"  # hanya untuk pengembangan lokal

    # Di luar dev (versi yang dikumpulkan atau dipasang di server) bawaannya live.
    # Mode mock hanya untuk pengembangan lokal atau demo yang diberi label SIMULASI.
    mode = os.environ.get("MAGMA_MODE", "").strip() or ("mock" if env == "dev" else "live")
    if mode not in {"mock", "live"}:
        raise RuntimeError("MAGMA_MODE harus mock atau live")
    if mode == "mock" and env != "dev" and not _bool("ALLOW_MOCK_DEMO", False):
        raise RuntimeError(
            "MAGMA_MODE=mock di luar APP_ENV=dev ditolak. Data simulasi tidak boleh tampil sebagai data MAGMA. "
            "Untuk demo berlabel SIMULASI, isi ALLOW_MOCK_DEMO=true secara sadar."
        )

    db_url = os.environ.get("DATABASE_URL", "").strip()
    if not db_url:
        data_dir = BACKEND_DIR / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        db_url = f"sqlite:///{(data_dir / 'vulkara.db').as_posix()}"

    return Settings(
        env=env,
        database_url=db_url,
        app_secret_key=secret,
        magma_mode=mode,
        magma_base_url=os.environ.get("MAGMA_BASE_URL", "").strip(),
        magma_app_id=os.environ.get("MAGMA_APP_ID", "").strip(),
        magma_secret_key=os.environ.get("MAGMA_SECRET_KEY", ""),
        magma_login_min_interval_seconds=max(
            MIN_LOGIN_INTERVAL_SECONDS, _int("MAGMA_LOGIN_MIN_INTERVAL_SECONDS", MIN_LOGIN_INTERVAL_SECONDS)
        ),
        magma_poll_interval_seconds=max(MIN_POLL_SECONDS, _int("MAGMA_POLL_INTERVAL_SECONDS", 300)),
        cache_max_age_seconds=max(1, _int("CACHE_MAX_AGE_SECONDS", 1800)),
        auto_ingest=_bool("AUTO_INGEST", True),
        cookie_secure=_bool("COOKIE_SECURE", env != "dev"),
        session_ttl_seconds=max(60, _int("SESSION_TTL_SECONDS", 12 * 3600)),
        public_base_url=os.environ.get("PUBLIC_BASE_URL", "").strip(),
        web_dir=REPO_DIR / "web",
        mock_fixture=BACKEND_DIR / "app" / "fixtures" / "magma_mock.json",
    )
