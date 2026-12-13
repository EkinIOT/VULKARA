"""Mesin basis data dan sesi SQLAlchemy. SQLite bawaan, PostgreSQL lewat DATABASE_URL."""
from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def utcnow() -> datetime:
    """Waktu UTC tanpa tzinfo (disimpan apa adanya di basis data)."""
    return datetime.now(UTC).replace(tzinfo=None)


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(UTC).replace(tzinfo=None)
    return dt.replace(microsecond=0).isoformat() + "Z"


def init_engine(database_url: str) -> Engine:
    global _engine, _SessionLocal
    kwargs: dict = {}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    _engine = create_engine(database_url, **kwargs)
    if database_url.startswith("sqlite"):

        @event.listens_for(_engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - sederhana
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()

    _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


def engine() -> Engine:
    assert _engine is not None, "init_engine belum dipanggil"
    return _engine


def new_session() -> Session:
    assert _SessionLocal is not None, "init_engine belum dipanggil"
    return _SessionLocal()


def get_db() -> Iterator[Session]:
    db = new_session()
    try:
        yield db
    finally:
        db.close()


# Basis data menolak ubah dan hapus pada audit_log (dokumen 5.4).
_SQLITE_AUDIT_TRIGGERS = [
    """CREATE TRIGGER IF NOT EXISTS audit_log_no_update BEFORE UPDATE ON audit_log
       BEGIN SELECT RAISE(ABORT, 'audit_log hanya bisa ditambah'); END""",
    """CREATE TRIGGER IF NOT EXISTS audit_log_no_delete BEFORE DELETE ON audit_log
       BEGIN SELECT RAISE(ABORT, 'audit_log hanya bisa ditambah'); END""",
]

_PG_AUDIT_TRIGGERS = [
    """CREATE OR REPLACE FUNCTION audit_log_append_only() RETURNS trigger AS $$
       BEGIN RAISE EXCEPTION 'audit_log hanya bisa ditambah'; END; $$ LANGUAGE plpgsql""",
    "DROP TRIGGER IF EXISTS audit_log_no_change ON audit_log",
    """CREATE TRIGGER audit_log_no_change BEFORE UPDATE OR DELETE ON audit_log
       FOR EACH ROW EXECUTE FUNCTION audit_log_append_only()""",
]


# Kolom yang ditambahkan setelah versi pertama. create_all tidak menambah kolom ke tabel yang sudah ada, jadi
# basis data lama (misalnya dari uji coba tim sebelumnya) dilengkapi di sini tanpa menghapus data.
_KOLOM_BARU = {
    "objek": [("lat", "FLOAT"), ("lon", "FLOAT"), ("sungai", "VARCHAR(200) DEFAULT '' NOT NULL")],
}


def _tambah_kolom_baru(eng: Engine) -> None:
    from sqlalchemy import inspect

    insp = inspect(eng)
    with eng.begin() as conn:
        for tabel, kolom in _KOLOM_BARU.items():
            if not insp.has_table(tabel):
                continue
            ada = {c["name"] for c in insp.get_columns(tabel)}
            for nama, tipe in kolom:
                if nama not in ada:
                    conn.execute(text(f"ALTER TABLE {tabel} ADD COLUMN {nama} {tipe}"))


def create_all() -> None:
    from . import models  # noqa: F401 - mendaftarkan tabel

    eng = engine()
    Base.metadata.create_all(eng)
    _tambah_kolom_baru(eng)
    triggers = _SQLITE_AUDIT_TRIGGERS if eng.dialect.name == "sqlite" else _PG_AUDIT_TRIGGERS
    if eng.dialect.name in {"sqlite", "postgresql"}:
        with eng.begin() as conn:
            for stmt in triggers:
                conn.execute(text(stmt))
