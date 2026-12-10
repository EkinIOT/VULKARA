"""Logika antrean tinjau, perbandingan versi, dan keputusan (fitur 2 sampai 4)."""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from .audit import append_audit
from .models import Gunung, Keputusan, Objek, User, VersiRekomendasi, utcnow

TINDAKAN = {
    "tidak_ada_perubahan": "Tidak ada perubahan",
    "dibatasi": "Dibatasi",
    "ditutup": "Ditutup",
    "perlu_info": "Perlu informasi tambahan",
    "tidak_terdampak": "Tidak terdampak",
}
JENIS = {"jalur": "Jalur", "desa": "Desa", "titik_kumpul": "Titik kumpul"}


class AturanDilanggar(Exception):
    def __init__(self, status: int, pesan: str):
        super().__init__(pesan)
        self.status = status
        self.pesan = pesan


def versi_terbaru(db: Session, gunung_id: int) -> VersiRekomendasi | None:
    return db.scalar(
        select(VersiRekomendasi)
        .where(VersiRekomendasi.gunung_id == gunung_id)
        .order_by(VersiRekomendasi.nomor.desc())
        .limit(1)
    )


def versi_sebelumnya(db: Session, v: VersiRekomendasi) -> VersiRekomendasi | None:
    return db.scalar(
        select(VersiRekomendasi).where(VersiRekomendasi.gunung_id == v.gunung_id, VersiRekomendasi.nomor == v.nomor - 1)
    )


def keputusan_terakhir(db: Session, objek_id: int, versi_id: int) -> Keputusan | None:
    return db.scalar(
        select(Keputusan)
        .where(Keputusan.objek_id == objek_id, Keputusan.versi_id == versi_id)
        .order_by(Keputusan.id.desc())
        .limit(1)
    )


def boleh_akses(user: User, gunung_id: int) -> bool:
    return user.gunung_id is None or user.gunung_id == gunung_id


def objek_terlihat(db: Session, user: User) -> list[Objek]:
    q = select(Objek).where(Objek.aktif.is_(True)).order_by(Objek.gunung_id, Objek.jenis, Objek.nama)
    if user.gunung_id is not None:
        q = q.where(Objek.gunung_id == user.gunung_id)
    return list(db.scalars(q))


@dataclass
class ItemAntrean:
    objek: Objek
    gunung: Gunung
    versi_baru: VersiRekomendasi | None
    versi_lama: VersiRekomendasi | None
    keputusan: Keputusan | None

    @property
    def status(self) -> str:
        if self.versi_baru is None:
            return "belum_ada_data"
        return "sudah_diputuskan" if self.keputusan is not None else "perlu_ditinjau"


def susun_antrean(db: Session, user: User) -> list[ItemAntrean]:
    out: list[ItemAntrean] = []
    cache: dict[int, tuple[VersiRekomendasi | None, VersiRekomendasi | None]] = {}
    for o in objek_terlihat(db, user):
        if o.gunung_id not in cache:
            baru = versi_terbaru(db, o.gunung_id)
            cache[o.gunung_id] = (baru, versi_sebelumnya(db, baru) if baru else None)
        baru, lama = cache[o.gunung_id]
        k = keputusan_terakhir(db, o.id, baru.id) if baru else None
        out.append(ItemAntrean(objek=o, gunung=o.gunung, versi_baru=baru, versi_lama=lama, keputusan=k))
    return out


_TOKEN = re.compile(r"\s+|[^\s]+")


def diff_kata(lama: str, baru: str) -> list[dict]:
    """Perbandingan per kata. Hanya menandai bagian yang berbeda, tidak menafsirkan isinya."""
    a, b = _TOKEN.findall(lama), _TOKEN.findall(baru)
    out: list[dict] = []

    def tambah(kind: str, teks: str) -> None:
        if not teks:
            return
        if out and out[-1]["k"] == kind:
            out[-1]["t"] += teks
        else:
            out.append({"k": kind, "t": teks})

    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == "equal":
            tambah("same", "".join(b[j1:j2]))
        else:
            tambah("del", "".join(a[i1:i2]))
            tambah("ins", "".join(b[j1:j2]))
    return out


def ambil_objek_untuk_user(db: Session, user: User, objek_id: int) -> Objek:
    o = db.get(Objek, objek_id)
    if o is None or not o.aktif:
        raise AturanDilanggar(404, "Objek tidak ditemukan")
    if not boleh_akses(user, o.gunung_id):
        # Sama dengan "tidak ditemukan" agar keberadaan objek di gunung lain tidak bocor.
        raise AturanDilanggar(404, "Objek tidak ditemukan")
    return o


def catat_keputusan(
    db: Session, user: User, objek_id: int, tindakan: str, catatan: str, tampil_publik: bool, secret: str
) -> Keputusan:
    o = ambil_objek_untuk_user(db, user, objek_id)
    if tindakan not in TINDAKAN:
        raise AturanDilanggar(422, "Tindakan tidak dikenal")
    catatan = catatan.strip()
    if not (1 <= len(catatan) <= 2000):
        raise AturanDilanggar(422, "Catatan wajib diisi (1 sampai 2000 karakter)")
    if tampil_publik and user.peran != "supervisor":
        raise AturanDilanggar(403, "Hanya supervisor yang boleh menampilkan keputusan di halaman publik")
    v = versi_terbaru(db, o.gunung_id)
    if v is None:
        raise AturanDilanggar(409, "Belum ada data rekomendasi untuk gunung ini")
    waktu = utcnow()
    k = Keputusan(
        objek_id=o.id, versi_id=v.id, tindakan=tindakan, catatan=catatan,
        tampil_publik=tampil_publik, user_id=user.id, dibuat_pada=waktu,
    )
    db.add(k)
    db.flush()
    append_audit(
        db, secret=secret, aksi="keputusan", aktor=f"{user.nama} ({user.peran})",
        objek_ref=o.nama, versi_ref=f"v{v.nomor}",
        detail={"tindakan": tindakan, "catatan": catatan, "tampil_publik": tampil_publik}, waktu=waktu,
    )
    db.commit()
    return k


def daftarkan_objek(db: Session, user: User, nama: str, jenis: str, gunung_id: int, secret: str) -> Objek:
    if user.peran != "supervisor":
        raise AturanDilanggar(403, "Hanya supervisor yang boleh mendaftarkan objek")
    if jenis not in JENIS:
        raise AturanDilanggar(422, "Jenis objek tidak dikenal")
    nama = nama.strip()
    if not (2 <= len(nama) <= 120):
        raise AturanDilanggar(422, "Nama objek 2 sampai 120 karakter")
    g = db.get(Gunung, gunung_id)
    if g is None or not boleh_akses(user, gunung_id):
        raise AturanDilanggar(404, "Gunung tidak ditemukan")
    ada = db.scalar(select(Objek).where(Objek.gunung_id == gunung_id, Objek.nama == nama))
    if ada is not None:
        raise AturanDilanggar(409, "Nama objek sudah terdaftar pada gunung ini")
    o = Objek(nama=nama, jenis=jenis, gunung_id=gunung_id)
    db.add(o)
    db.flush()
    append_audit(
        db, secret=secret, aksi="objek_didaftarkan", aktor=f"{user.nama} ({user.peran})",
        objek_ref=nama, detail={"jenis": jenis, "gunung": g.nama},
    )
    db.commit()
    return o
