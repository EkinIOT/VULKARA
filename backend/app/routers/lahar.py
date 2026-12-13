"""JendelaLahar untuk petugas dan supervisor. Lihat app/lahar.py untuk cara kerja dan batasannya."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, state
from .. import lahar as LH
from .. import layanan as L
from ..db import get_db, iso, utcnow
from ..magma.ingest import versi_terbaru
from ..models import JENIS_OBJEK, TINDAKAN, Gunung, JendelaLahar, KejadianLetusan, KeputusanLahar, LaporanVar, Objek
from ..models import Pengguna, PengaturanLahar, PrakiraanHujan
from ..runtime import rt
from ..schemas import JendelaManualIn, KeputusanLaharIn, PengaturanLaharIn
from ..security import pengguna_saat_ini, wajib_supervisor

router = APIRouter(prefix="/api/petugas/lahar", tags=["jendela-lahar"])

KodeGunung = Path(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")


def _gunung(db: Session, kode: str, p: Pengguna) -> Gunung:
    g = db.scalar(select(Gunung).where(Gunung.kode == kode, Gunung.sumber == rt().settings.mode_data))
    if g is None:
        raise HTTPException(404, "Gunung tidak ditemukan")
    if not p.boleh_gunung(g.kode):
        raise HTTPException(403, "Gunung ini di luar wewenang Anda")
    return g


def _meta(db: Session) -> dict:
    s = rt().settings
    m = L.meta(db, s)
    m["catatan_lahar"] = LH.CATATAN
    m["sumber_hujan"] = "contoh" if s.simulasi else s.lahar_hujan_sumber
    m["lahar_galat"] = state.get(db, LH.KUNCI_GALAT)
    return m


def _pengaturan_dict(a: PengaturanLahar | None) -> dict | None:
    if a is None:
        return None
    return {
        "adm4_hulu": a.adm4_hulu,
        "ambang_mm_3jam": a.ambang_mm_3jam,
        "sumber_ambang": a.sumber_ambang,
        "durasi_jam": a.durasi_jam,
        "diatur_at": iso(a.diatur_at),
    }


@router.get("")
def ringkasan(db: Session = Depends(get_db), p: Pengguna = Depends(pengguna_saat_ini)):
    s = rt().settings
    sekarang = utcnow()
    items = []
    for g in L.daftar_gunung(db, s):
        if not p.boleh_gunung(g.kode):
            continue
        v = versi_terbaru(db, g.id)
        relevan, lain = LH.objek_relevan(db, g, v)
        aktif = LH.jendela_aktif(db, g.id, sekarang)
        if not relevan and aktif is None:
            continue
        perlu = 0
        if aktif is not None:
            perlu = sum(1 for r in relevan if LH.keputusan_untuk(db, r.objek.id, aktif.id) is None)
        atur = LH.pengaturan(db, g.id)
        prak = LH.prakiraan_dict(db.scalar(select(PrakiraanHujan).where(PrakiraanHujan.gunung_id == g.id)), atur)
        items.append(
            {
                "kode": g.kode,
                "nama": g.nama,
                "wilayah": g.wilayah,
                "level": v.level if v else None,
                "level_label": v.level_label if v else "Belum ada data",
                "jendela": LH.jendela_dict(aktif or LH.jendela_terakhir(db, g.id), sekarang),
                "jumlah_objek_alur_sungai": len(relevan),
                "jumlah_objek_lain": lain,
                "jumlah_perlu_ditinjau": perlu,
                "laporan_terakhir": LH.laporan_dict(LH.laporan_terakhir(db, g.id)),
                "pengaturan": _pengaturan_dict(atur),
                "prakiraan": {
                    "sumber": prak["sumber"],
                    "diambil_at": prak["diambil_at"],
                    "slot_melewati_ambang": sum(1 for sl in prak["slot"] if sl["melewati_ambang"]),
                    "tp_tertinggi": max((LH._angka(sl.get("tp")) for sl in prak["slot"]), default=None),
                }
                if prak
                else None,
            }
        )
    items.sort(key=lambda i: (not (i["jendela"] or {}).get("aktif"), -i["jumlah_perlu_ditinjau"], i["nama"]))
    return {
        "meta": _meta(db),
        "jumlah_jendela_aktif": sum(1 for i in items if (i["jendela"] or {}).get("aktif")),
        "jumlah_perlu_ditinjau": sum(i["jumlah_perlu_ditinjau"] for i in items),
        "items": items,
    }


@router.get("/{kode}")
def detail(kode: str = KodeGunung, db: Session = Depends(get_db), p: Pengguna = Depends(pengguna_saat_ini)):
    s = rt().settings
    g = _gunung(db, kode, p)
    sekarang = utcnow()
    v = versi_terbaru(db, g.id)
    relevan, lain = LH.objek_relevan(db, g, v)
    aktif = LH.jendela_aktif(db, g.id, sekarang)
    atur = LH.pengaturan(db, g.id)

    objek = []
    for r in relevan:
        o = r.objek
        k = LH.keputusan_untuk(db, o.id, aktif.id) if aktif else None
        objek.append(
            {
                "id": o.id,
                "nama": o.nama,
                "jenis": o.jenis,
                "jenis_label": JENIS_OBJEK[o.jenis],
                "keterangan": o.keterangan,
                "sungai": o.sungai,
                "lat": o.lat,
                "lon": o.lon,
                "alasan": r.alasan,
                "lokasi": r.lokasi,
                "keputusan": LH.keputusan_lahar_dict(k) if k else None,
                "perlu_ditinjau": bool(aktif) and k is None,
            }
        )

    riwayat_gb = []
    for lap in db.scalars(
        select(LaporanVar).where(LaporanVar.gunung_id == g.id).order_by(LaporanVar.id.desc()).limit(60)
    ):
        d = LH.laporan_dict(lap)
        if d["getaran_banjir"]:
            riwayat_gb.append(d)
        if len(riwayat_gb) >= 10:
            break

    letusan = [
        {
            "waktu_lokal": e.waktu_lokal,
            "waktu": iso(e.waktu),
            "tingkat_aktivitas": e.tingkat_aktivitas,
            "deskripsi_visual": e.deskripsi_visual,
            "url_magma": e.url_magma,
            "sumber": LH.LABEL_CONTOH if e.sumber == "simulasi" else f"{LH.SUMBER_MAGMA} (VEN)",
        }
        for e in db.scalars(
            select(KejadianLetusan)
            .where(KejadianLetusan.gunung_id == g.id)
            .order_by(KejadianLetusan.waktu.desc().nulls_last(), KejadianLetusan.id.desc())
            .limit(5)
        )
    ]

    riwayat_jendela = [
        LH.jendela_dict(j, sekarang)
        for j in db.scalars(
            select(JendelaLahar).where(JendelaLahar.gunung_id == g.id).order_by(JendelaLahar.nomor.desc()).limit(5)
        )
    ]

    return {
        "meta": _meta(db),
        "gunung": {"kode": g.kode, "nama": g.nama, "wilayah": g.wilayah},
        "versi": L.versi_dict(v, s) if v else None,
        "kalimat_lahar": LH.kalimat_lahar(v.teks_rekomendasi) if v else [],
        "laporan_terakhir": LH.laporan_dict(LH.laporan_terakhir(db, g.id)),
        "riwayat_getaran_banjir": riwayat_gb,
        "letusan_terbaru": letusan,
        "prakiraan": LH.prakiraan_dict(
            db.scalar(select(PrakiraanHujan).where(PrakiraanHujan.gunung_id == g.id)), atur
        ),
        "pengaturan": _pengaturan_dict(atur),
        "jendela": LH.jendela_dict(aktif, sekarang),
        "riwayat_jendela": riwayat_jendela,
        "objek": objek,
        "jumlah_objek_lain": lain,
        "pilihan_tindakan": [{"kode": k, "label": t} for k, t in TINDAKAN.items()],
    }


@router.post("/{kode}/keputusan", status_code=201)
def keputusan(
    body: KeputusanLaharIn,
    kode: str = KodeGunung,
    db: Session = Depends(get_db),
    p: Pengguna = Depends(pengguna_saat_ini),
):
    g = _gunung(db, kode, p)
    aktif = LH.jendela_aktif(db, g.id)
    if aktif is None:
        raise HTTPException(409, "Tidak ada jendela lahar aktif untuk gunung ini")
    if body.jendela_id != aktif.id:
        raise HTTPException(409, "Jendela lahar sudah berganti. Muat ulang dan tinjau lagi.")
    o = db.get(Objek, body.objek_id)
    if o is None or not o.aktif or o.gunung_id != g.id:
        raise HTTPException(404, "Objek tidak ditemukan pada gunung ini")
    relevan, _ = LH.objek_relevan(db, g, versi_terbaru(db, g.id))
    if o.id not in {r.objek.id for r in relevan}:
        raise HTTPException(409, "Objek ini tidak ditandai untuk jendela lahar")
    k = KeputusanLahar(objek_id=o.id, jendela_id=aktif.id, pengguna_id=p.id, tindakan=body.tindakan, catatan=body.catatan)
    db.add(k)
    db.flush()
    audit.catat(
        db,
        "keputusan_lahar_dibuat",
        "keputusan_lahar",
        k.id,
        {
            "objek_id": o.id,
            "objek": o.nama,
            "gunung": g.kode,
            "jendela_id": aktif.id,
            "jendela_nomor": aktif.nomor,
            "tindakan": body.tindakan,
            "catatan": body.catatan,
        },
        aktor=p,
    )
    db.refresh(k)
    return {"keputusan": LH.keputusan_lahar_dict(k)}


@router.post("/{kode}/jendela/buka", status_code=201)
def buka_manual(
    body: JendelaManualIn,
    kode: str = KodeGunung,
    db: Session = Depends(get_db),
    p: Pengguna = Depends(wajib_supervisor),
):
    """Untuk sinyal yang tidak masuk otomatis, misalnya peringatan dini cuaca BMKG atau laporan pengamat hulu."""
    g = _gunung(db, kode, p)
    j = LH.buka_atau_perpanjang(
        db,
        g,
        {
            "jenis": "manual",
            "kunci": f"manual:{iso(utcnow())}:{p.id}",
            "ringkas": "Dibuka manual oleh supervisor",
            "catatan": body.catatan,
            "oleh": p.nama,
            "sumber": "Keputusan supervisor (bukan informasi PVMBG)",
        },
        rt().settings.mode_data,
        aktor=p,
    )
    db.commit()
    return {"jendela": LH.jendela_dict(j)}


@router.post("/{kode}/jendela/tutup")
def tutup(
    body: JendelaManualIn,
    kode: str = KodeGunung,
    db: Session = Depends(get_db),
    p: Pengguna = Depends(wajib_supervisor),
):
    g = _gunung(db, kode, p)
    aktif = LH.jendela_aktif(db, g.id)
    if aktif is None:
        raise HTTPException(409, "Tidak ada jendela lahar aktif")
    LH.tutup_manual(db, aktif, body.catatan, p)
    return {"jendela": LH.jendela_dict(aktif)}


@router.post("/{kode}/pengaturan")
def atur(
    body: PengaturanLaharIn,
    kode: str = KodeGunung,
    db: Session = Depends(get_db),
    p: Pengguna = Depends(wajib_supervisor),
):
    g = _gunung(db, kode, p)
    a = LH.pengaturan(db, g.id)
    sebelum = _pengaturan_dict(a)
    if a is None:
        a = PengaturanLahar(gunung_id=g.id)
        db.add(a)
    a.adm4_hulu = body.adm4_hulu
    a.ambang_mm_3jam = body.ambang_mm_3jam
    a.sumber_ambang = body.sumber_ambang.strip()
    a.durasi_jam = body.durasi_jam
    a.diatur_oleh_id = p.id
    a.diatur_at = utcnow().replace(microsecond=0)
    db.flush()
    audit.catat(
        db,
        "pengaturan_lahar_diubah",
        "pengaturan_lahar",
        a.id,
        {"gunung": g.kode, "sebelum": sebelum, "sesudah": json.loads(json.dumps(_pengaturan_dict(a)))},
        aktor=p,
    )
    s = rt().settings
    peringatan = None
    if not s.simulasi and a.adm4_hulu and s.lahar_hujan_sumber != "bmkg":
        peringatan = "Prakiraan BMKG belum diaktifkan di server (LAHAR_HUJAN_SUMBER=bmkg). Kode adm4 disimpan."
    return {"pengaturan": _pengaturan_dict(a), "peringatan": peringatan}
