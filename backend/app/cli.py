"""Perintah administrasi: python -m app.cli <perintah>."""
from __future__ import annotations

import argparse
import getpass
import secrets
import sys

from sqlalchemy import select

from .audit import append_audit
from .config import load_settings
from .db import Base, make_engine, make_session_factory
from .ingest import ingest_snapshots
from .magma_client import MagmaNotConfigured, MockMagmaClient, PollGuard
from .models import AppState, Gunung, Objek, User
from .scheduler import jalankan_sekali
from .security import hash_pin, normalize_hp


def _siap():
    s = load_settings()
    engine = make_engine(s.database_url)
    Base.metadata.create_all(engine)
    return s, make_session_factory(engine)


def _tambah_user(db, secret, nama, hp, pin, peran, gunung_id=None):
    hp = normalize_hp(hp)
    if db.scalar(select(User).where(User.nomor_hp == hp)):
        raise SystemExit(f"Nomor {hp} sudah terdaftar")
    u = User(nama=nama, nomor_hp=hp, pin_hash=hash_pin(pin), peran=peran, gunung_id=gunung_id)
    db.add(u)
    db.flush()
    append_audit(db, secret=secret, aksi="pengguna_dibuat", aktor="admin-cli", objek_ref=nama, detail={"peran": peran})
    db.commit()
    return u


def cmd_init_db(_args):
    s, _ = _siap()
    print(f"Basis data siap: {s.database_url.split('///')[0]}///...")


def cmd_ingest(_args):
    s, sf = _siap()
    from .magma_client import LiveMagmaClient

    guard = PollGuard(3, s.magma_login_min_interval_seconds)
    if s.magma_mode == "mock":
        def step():
            with sf() as db:
                row = db.get(AppState, "mock_step")
                return int(row.value) if row else 0
        client = MockMagmaClient(s.mock_fixture, step)
    else:
        client = LiveMagmaClient(s.magma_base_url, s.magma_app_id, s.magma_secret_key, guard)
    try:
        h = jalankan_sekali(sf, client, guard, s.app_secret_key)
    except MagmaNotConfigured as exc:
        raise SystemExit(f"Gagal: {exc}")
    print(f"Versi baru: {h.versi_baru or '-'} | tidak berubah: {h.tidak_berubah or '-'} | dilewati: {h.dilewati or '-'}")


def cmd_buat_user(args):
    s, sf = _siap()
    pin = getpass.getpass("PIN (6 sampai 12 angka): ")
    if pin != getpass.getpass("Ulangi PIN: "):
        raise SystemExit("PIN tidak sama")
    with sf() as db:
        gid = None
        if args.gunung:
            g = db.scalar(select(Gunung).where(Gunung.kode == args.gunung))
            if g is None:
                raise SystemExit("Kode gunung tidak ditemukan (jalankan ingest dulu)")
            gid = g.id
        u = _tambah_user(db, s.app_secret_key, args.nama, args.hp, pin, args.peran, gid)
        print(f"Pengguna dibuat: {u.nama} ({u.peran}) {u.nomor_hp}")


def cmd_seed_demo(_args):
    """Data demo lokal. PIN acak dicetak sekali ke terminal ini dan tidak disimpan di berkas mana pun."""
    s, sf = _siap()
    if not s.is_dev:
        raise SystemExit("seed-demo hanya untuk APP_ENV=dev")
    if s.magma_mode != "mock":
        raise SystemExit("seed-demo hanya untuk MAGMA_MODE=mock")
    guard = PollGuard(3, s.magma_login_min_interval_seconds)
    with sf() as db:
        if db.scalar(select(User)) is not None:
            raise SystemExit("Basis data sudah berisi pengguna. Hapus berkas basis data jika ingin mengulang.")
        step = MockMagmaClient(s.mock_fixture, lambda: 0)
        ingest_snapshots(db, step.fetch(), secret=s.app_secret_key, sumber="mock")
        ga = db.scalar(select(Gunung).where(Gunung.kode == "GC-A"))
        for nama, jenis in [
            ("Jalur Pendakian Contoh Utara", "jalur"), ("Jalur Pendakian Contoh Selatan", "jalur"),
            ("Desa Contoh Satu", "desa"), ("Desa Contoh Dua", "desa"), ("Titik Kumpul Contoh 1", "titik_kumpul"),
        ]:
            db.add(Objek(nama=nama, jenis=jenis, gunung_id=ga.id))
        db.commit()
        pin_sup, pin_pet = (str(secrets.randbelow(10**8)).zfill(8) for _ in range(2))
        _tambah_user(db, s.app_secret_key, "Supervisor Contoh", "081200000001", pin_sup, "supervisor")
        _tambah_user(db, s.app_secret_key, "Petugas Contoh", "081200000002", pin_pet, "petugas", ga.id)
    print("Data demo dibuat (SIMULASI, gunung fiktif).")
    print(f"  Supervisor  HP 081200000001  PIN {pin_sup}")
    print(f"  Petugas     HP 081200000002  PIN {pin_pet}")
    print("PIN hanya tampil sekali. Catat sekarang.")


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db").set_defaults(fn=cmd_init_db)
    sub.add_parser("ingest").set_defaults(fn=cmd_ingest)
    sub.add_parser("seed-demo").set_defaults(fn=cmd_seed_demo)
    b = sub.add_parser("buat-user")
    b.add_argument("--nama", required=True)
    b.add_argument("--hp", required=True)
    b.add_argument("--peran", choices=["petugas", "supervisor"], required=True)
    b.add_argument("--gunung", help="kode gunung untuk membatasi cakupan (opsional)")
    b.set_defaults(fn=cmd_buat_user)
    args = p.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
