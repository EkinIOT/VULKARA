"""Perintah administrasi lewat terminal server (tidak ada fungsi admin di web, sesuai aturan keamanan).

  python -m app.cli buat-pengguna --nama "Budi" --no-hp 081234567890 --peran supervisor [--gunung SIM-A,SIM-B]
  python -m app.cli nonaktifkan-pengguna --no-hp 081234567890
  python -m app.cli tarik                      # satu kali penarikan data sekarang
  python -m app.cli seed-demo                  # SIMULASI: pengguna + objek contoh
  python -m app.cli verifikasi-audit
"""
from __future__ import annotations

import argparse
import getpass
import re
import sys

from sqlalchemy import select

from . import audit
from .config import load_settings
from .db import create_all, init_engine, new_session
from .magma.ingest import tarik_sekali
from .models import PERAN, Gunung, Objek, Pengguna
from .security import hash_pin


def _siapkan():
    s = load_settings()
    init_engine(s.database_url)
    create_all()
    audit.set_key(s.audit_hmac_key)
    return s


def _minta_pin() -> str:
    pin = getpass.getpass("PIN (6-12 digit): ")
    if not re.fullmatch(r"[0-9]{6,12}", pin):
        sys.exit("PIN harus 6-12 digit angka")
    if getpass.getpass("Ulangi PIN: ") != pin:
        sys.exit("PIN tidak sama")
    return pin


def buat_pengguna(nama: str, no_hp: str, peran: str, gunung: str, pin: str | None = None) -> None:
    if peran not in PERAN:
        sys.exit(f"peran harus salah satu dari {PERAN}")
    if not re.fullmatch(r"\+?[0-9]{8,15}", no_hp):
        sys.exit("nomor HP tidak valid")
    pin = pin or _minta_pin()
    with new_session() as db:
        if db.scalar(select(Pengguna).where(Pengguna.no_hp == no_hp)):
            sys.exit("nomor HP sudah terdaftar")
        p = Pengguna(nama=nama, no_hp=no_hp, pin_hash=hash_pin(pin), peran=peran, batas_gunung=gunung)
        db.add(p)
        db.flush()
        audit.catat(db, "pengguna_dibuat", "pengguna", p.id, {"peran": peran, "batas_gunung": gunung})
        print(f"Pengguna #{p.id} dibuat ({peran}).")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m app.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("buat-pengguna")
    b.add_argument("--nama", required=True)
    b.add_argument("--no-hp", required=True)
    b.add_argument("--peran", required=True, choices=PERAN)
    b.add_argument("--gunung", default="", help="kode gunung dipisah koma; kosong = semua")
    n = sub.add_parser("nonaktifkan-pengguna")
    n.add_argument("--no-hp", required=True)
    sub.add_parser("tarik")
    sub.add_parser("seed-demo")
    sub.add_parser("verifikasi-audit")
    sub.add_parser("status-login")
    args = ap.parse_args(argv)

    s = _siapkan()
    if args.cmd == "buat-pengguna":
        buat_pengguna(args.nama, args.no_hp, args.peran, args.gunung)
    elif args.cmd == "nonaktifkan-pengguna":
        with new_session() as db:
            p = db.scalar(select(Pengguna).where(Pengguna.no_hp == args.no_hp))
            if not p:
                sys.exit("tidak ditemukan")
            p.aktif = False
            db.flush()
            audit.catat(db, "pengguna_dinonaktifkan", "pengguna", p.id, {})
            print("dinonaktifkan")
    elif args.cmd == "tarik":
        from .magma.ingest import simpan
        from .main import buat_client

        # Tanpa tarik_sekali agar galat tampil langsung di terminal, bukan hanya dicatat.
        client = buat_client(s)
        data = client.ambil_status()
        with new_session() as db:
            print(f"OK: {len(data)} gunung diterima, versi baru: {simpan(db, data, client.sumber)}")
    elif args.cmd == "seed-demo":
        seed_demo(s)
    elif args.cmd == "status-login":
        from . import state

        with new_session() as db:
            print("percobaan terakhir:", state.get(db, "magma_login_terakhir"), "UTC")
            print("hasil:", state.get(db, "magma_login_hasil", "tidak tercatat (sebelum fitur ini ada)"))
    elif args.cmd == "verifikasi-audit":
        with new_session() as db:
            print(audit.verifikasi_rantai(db).as_dict())


DEMO_PENGGUNA = [
    # (nama, no_hp, peran, PIN) — HANYA untuk demo SIMULASI. Jangan dipakai di mode live.
    ("Sinta (Supervisor BPBD, demo)", "081100000001", "supervisor", "246810"),
    ("Agus (Petugas BPBD, demo)", "081100000002", "petugas", "135790"),
]

DEMO_OBJEK = [
    ("SIM-A", "jalur", "Jalur Pendakian Utara", "Pos 1 di Desa Sukamaju"),
    ("SIM-A", "jalur", "Jalur Pendakian Selatan", "Pos 1 di Desa Wates"),
    ("SIM-A", "desa", "Desa Sukamaju", "Sekitar 4 km dari kawah, sisi utara"),
    ("SIM-A", "desa", "Desa Wates", "Hilir Kali Watu, sekitar 6 km tenggara"),
    ("SIM-A", "desa", "Desa Jernih Kidul", "Hilir Kali Jernih"),
    ("SIM-A", "titik_kumpul", "Lapangan Balai Desa Sukamaju", ""),
    ("SIM-B", "jalur", "Jalur Wisata Kawah B", ""),
]


def seed_demo(s) -> None:
    if not s.simulasi:
        sys.exit("seed-demo hanya untuk mode SIMULASI")
    from .main import buat_client

    tarik_sekali(buat_client(s))
    with new_session() as db:
        ada = {p.no_hp for p in db.scalars(select(Pengguna))}
    for nama, hp, peran, pin in DEMO_PENGGUNA:
        if hp not in ada:
            buat_pengguna(nama, hp, peran, "", pin=pin)
    with new_session() as db:
        if db.scalar(select(Objek).limit(1)) is None:
            for kode, jenis, nama, ket in DEMO_OBJEK:
                g = db.scalar(select(Gunung).where(Gunung.kode == kode))
                o = Objek(gunung_id=g.id, jenis=jenis, nama=nama, keterangan=ket)
                db.add(o)
                db.flush()
                audit.catat(db, "objek_didaftarkan", "objek", o.id, {"gunung": kode, "jenis": jenis, "nama": nama})
    print("Data demo SIMULASI siap. Akun demo:")
    for nama, hp, peran, pin in DEMO_PENGGUNA:
        print(f"  {peran:10s} no HP {hp}  PIN {pin}")


if __name__ == "__main__":
    main()
