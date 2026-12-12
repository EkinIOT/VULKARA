from app.diff import banding_kata


def _gabung(ops, kecuali):
    return "".join(o["teks"] for o in ops if o["op"] != kecuali)


def test_diff_merekonstruksi_teks_asli():
    lama = "Tidak beraktivitas dalam radius 3 km.\nTetap tenang."
    baru = "Tidak beraktivitas dalam radius 5 km dan sektor tenggara 7 km.\nTetap tenang."
    ops = banding_kata(lama, baru)
    assert _gabung(ops, "hapus") == baru
    assert _gabung(ops, "tambah") == lama
    assert {"op": "hapus", "teks": "3"} in ops


def test_diff_teks_sama():
    assert banding_kata("a b", "a b") == [{"op": "sama", "teks": "a b"}]


def test_diff_dari_kosong():
    assert banding_kata("", "teks baru") == [{"op": "tambah", "teks": "teks baru"}]
