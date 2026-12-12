"""Perbandingan kata per kata antara dua teks rekomendasi (dokumen 5.2).

Hanya menandai bagian yang dihapus dan ditambah. Tidak menafsirkan isi. Spasi dan baris baru dipertahankan
sehingga menggabungkan semua potongan `sama` + `tambah` menghasilkan teks baru persis, dan `sama` + `hapus`
menghasilkan teks lama persis.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

_TOKEN = re.compile(r"\s+|[^\s]+")


def _token(teks: str) -> list[str]:
    return _TOKEN.findall(teks)


def banding_kata(lama: str, baru: str) -> list[dict[str, str]]:
    a, b = _token(lama), _token(baru)
    ops: list[dict[str, str]] = []

    def tambah(op: str, potongan: list[str]) -> None:
        if not potongan:
            return
        teks = "".join(potongan)
        if ops and ops[-1]["op"] == op:
            ops[-1]["teks"] += teks
        else:
            ops.append({"op": op, "teks": teks})

    for tag, i1, i2, j1, j2 in SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag == "equal":
            tambah("sama", a[i1:i2])
        else:
            tambah("hapus", a[i1:i2])
            tambah("tambah", b[j1:j2])
    return ops
