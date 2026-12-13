"""JendelaLahar: menutup celah lahar dalam alur tindak lanjut VULKARA.

Masalah: antrean tinjau inti hanya bergerak saat teks rekomendasi PVMBG berubah. Bahaya lahar justru naik saat
rekomendasi TIDAK berubah (rekomendasi Semeru tetap sama berbulan-bulan, sementara banjir lahar terjadi berkali-kali
di musim hujan; banjir lahar Marapi Mei 2024 terjadi saat status tetap Level II). Jadi objek di alur sungai tidak
pernah ditandai untuk ditinjau pada saat yang paling penting.

Cara kerja (tidak memprediksi, tidak mengubah data, tidak menyatakan aman):
- Sinyal resmi MAGMA, ditampilkan apa adanya:
  * kalimat kegempaan "Getaran Banjir" pada laporan VAR (rekaman seismograf PVMBG untuk aliran banjir/lahar);
  * kalimat rekomendasi yang menyebut lahar dan nama sungai;
  * kejadian letusan (VEN) terbaru;
  * Kawasan Rawan Bencana dan overlay pemodelan PVMBG di titik objek (Geohazard Location Awareness).
- Sinyal dari luar MAGMA, opsional dan selalu berlabel sumbernya: prakiraan hujan BMKG per desa (adm4) yang
  dibandingkan dengan ambang yang DITETAPKAN BPBD beserta sumbernya. Di mode simulasi dipakai DATA CONTOH.
- Pemicu (Getaran Banjir baru, prakiraan hujan melewati ambang BPBD, atau dibuka manual oleh supervisor) membuka
  "jendela" untuk satu gunung. Selama jendela terbuka, objek di alur sungai pada gunung itu wajib ditinjau dan
  keputusannya tercatat di rekam jejak berantai HMAC.
- Jendela berakhir sendiri bila tidak ada pemicu baru selama durasi yang ditetapkan BPBD. Berakhirnya jendela
  bukan pernyataan aman, dan layar selalu mengatakan itu.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import audit, state
from .config import Settings
from .db import iso, utcnow
from .models import (
    JENIS_OBJEK,
    TINDAKAN,
    CekLokasi,
    Gunung,
    JendelaLahar,
    KejadianLetusan,
    KeputusanLahar,
    LaporanVar,
    Objek,
    Pengguna,
    PengaturanLahar,
    PrakiraanHujan,
    VersiRekomendasi,
)

log = logging.getLogger("vulkara.lahar")

SUMBER_MAGMA = "MAGMA Indonesia, PVMBG"
SUMBER_BMKG = "Sumber: BMKG. Prakiraan cuaca BMKG, bukan data MAGMA/PVMBG"
LABEL_CONTOH = "DATA CONTOH (simulasi). Bukan data BMKG, bukan data MAGMA"
CATATAN = (
    "Jendela lahar mengumpulkan sinyal resmi dan meminta objek di alur sungai ditinjau. Ini bukan peringatan "
    "resmi PVMBG, bukan prediksi lahar, dan berakhirnya jendela tidak berarti aman."
)
KUNCI_GALAT = "lahar_terakhir_galat"
KUNCI_HUJAN = "lahar_hujan_terakhir_tarik"
KUNCI_PEMICU = "lahar_pemicu_terpakai"  # + ":<gunung_id>", daftar kunci pemicu yang sudah dipakai

POLA_GETARAN_BANJIR = re.compile(r"getaran\s+banjir", re.IGNORECASE)
JENIS_ALUR_SUNGAI = {"jembatan", "lokasi_kerja"}
CEK_LOKASI_PER_PUTARAN = 3
CEK_LOKASI_UMUR = timedelta(days=7)
JENDELA_HUJAN = timedelta(hours=24)


# ---------------------------------------------------------------------------------------------------------
# Membaca teks resmi tanpa mengubahnya
# ---------------------------------------------------------------------------------------------------------


def _norm(teks: str) -> str:
    return re.sub(r"\s+", " ", teks or "").strip().lower()


def baris(teks: str) -> list[str]:
    """Pecah teks rekomendasi per baris. Setiap baris dikembalikan apa adanya (hanya spasi tepi dibuang)."""
    return [b.strip() for b in (teks or "").replace("\r\n", "\n").split("\n") if b.strip()]


def kalimat_getaran_banjir(gempa: list[str]) -> list[str]:
    return [g for g in gempa if POLA_GETARAN_BANJIR.search(g or "")]


def kalimat_lahar(teks_rekomendasi: str) -> list[str]:
    return [b for b in baris(teks_rekomendasi) if "lahar" in b.lower()]


def kalimat_menyebut(teks_rekomendasi: str, nama_sungai: str) -> list[str]:
    """Baris rekomendasi yang menyebut nama sungai (pencocokan teks biasa, tanpa tafsir)."""
    kunci = _norm(nama_sungai)
    if len(kunci) < 3:
        return []
    return [b for b in baris(teks_rekomendasi) if kunci in _norm(b)]


# ---------------------------------------------------------------------------------------------------------
# Penyimpanan data sumber
# ---------------------------------------------------------------------------------------------------------


def _parse_iso(nilai: str | None) -> datetime | None:
    if not nilai:
        return None
    teks = nilai.strip().replace(" ", "T", 1)
    if teks.endswith("Z"):
        teks = teks[:-1]
    try:
        dt = datetime.fromisoformat(teks)
    except ValueError:
        return None
    return dt.replace(tzinfo=None)


def simpan_laporan(db: Session, g: Gunung, lap: dict[str, Any], sumber: str) -> LaporanVar | None:
    """Simpan laporan VAR bila belum ada (unik per gunung + noticenumber). Mengembalikan baris baru atau None."""
    nomor = str(lap.get("noticenumber") or "").strip()
    if not nomor:
        return None
    ada = db.scalar(select(LaporanVar).where(LaporanVar.gunung_id == g.id, LaporanVar.noticenumber == nomor))
    if ada is not None:
        return None
    row = LaporanVar(
        gunung_id=g.id,
        noticenumber=nomor[:32],
        tanggal=str(lap.get("tanggal") or "")[:16],
        periode=str(lap.get("periode") or ""),
        periode_akhir=_parse_iso(lap.get("periode_akhir")),
        klimatologi=str(lap.get("klimatologi") or ""),
        gempa_json=json.dumps([str(x) for x in lap.get("gempa") or []], ensure_ascii=False),
        url_magma=str(lap.get("url_magma") or "")[:300],
        sumber=sumber,
        diambil_at=utcnow().replace(microsecond=0),
    )
    db.add(row)
    db.flush()
    return row


def simpan_letusan(db: Session, items: list[dict[str, Any]], sumber: str) -> int:
    if not items:
        return 0
    per_kode = {g.kode: g.id for g in db.scalars(select(Gunung).where(Gunung.sumber == sumber))}
    baru = 0
    for it in items:
        gid = per_kode.get(it.get("kode"))
        if gid is None or db.scalar(select(KejadianLetusan.id).where(KejadianLetusan.uuid == it["uuid"])):
            continue
        db.add(
            KejadianLetusan(
                uuid=it["uuid"][:64],
                gunung_id=gid,
                waktu=it.get("waktu"),
                waktu_lokal=str(it.get("waktu_lokal") or "")[:40],
                tingkat_aktivitas=str(it.get("tingkat_aktivitas") or "")[:60],
                deskripsi_visual=str(it.get("deskripsi_visual") or ""),
                url_magma=str(it.get("url_magma") or "")[:300],
                sumber=sumber,
                diambil_at=utcnow().replace(microsecond=0),
            )
        )
        baru += 1
    db.commit()
    return baru


def objek_perlu_cek_lokasi(db: Session, s: Settings, batas: int = CEK_LOKASI_PER_PUTARAN) -> list[Objek]:
    sekarang = utcnow()
    hasil = []
    q = (
        select(Objek)
        .join(Gunung)
        .where(Objek.aktif.is_(True), Objek.lat.is_not(None), Objek.lon.is_not(None), Gunung.sumber == s.mode_data)
        .order_by(Objek.id)
    )
    for o in db.scalars(q):
        c = db.scalar(select(CekLokasi).where(CekLokasi.objek_id == o.id))
        if c is None or c.lat != o.lat or c.lon != o.lon or sekarang - c.diambil_at > CEK_LOKASI_UMUR:
            hasil.append(o)
        if len(hasil) >= batas:
            break
    return hasil


def simpan_cek_lokasi(db: Session, o: Objek, data: dict[str, Any], sumber: str) -> CekLokasi:
    c = db.scalar(select(CekLokasi).where(CekLokasi.objek_id == o.id))
    if c is None:
        c = CekLokasi(objek_id=o.id, lat=o.lat, lon=o.lon, sumber=sumber)
        db.add(c)
    c.lat, c.lon = o.lat, o.lon
    c.data_json = json.dumps(data, ensure_ascii=False)
    c.sumber = sumber
    c.diambil_at = utcnow().replace(microsecond=0)
    db.commit()
    return c


def cek_lokasi_dict(c: CekLokasi | None) -> dict[str, Any] | None:
    if c is None:
        return None
    d = json.loads(c.data_json or "{}")
    d["diambil_at"] = iso(c.diambil_at)
    d["sumber"] = LABEL_CONTOH if c.sumber == "simulasi" else f"{SUMBER_MAGMA} (Geohazard Location Awareness)"
    d["catatan_overlay"] = (
        "Overlay pemodelan PVMBG bukan zona KRB; tampilkan keterangannya apa adanya." if d.get("volcano_advisory") else None
    )
    return d


# ---------------------------------------------------------------------------------------------------------
# Prakiraan hujan (di luar MAGMA): BMKG atau DATA CONTOH
# ---------------------------------------------------------------------------------------------------------


def parse_bmkg(data: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Respons https://api.bmkg.go.id/publik/prakiraan-cuaca?adm4=... → (lokasi, slot 3-jam apa adanya)."""
    lokasi = data.get("lokasi") or {}
    slot: list[dict[str, Any]] = []
    for blok in data.get("data") or []:
        for hari in blok.get("cuaca") or []:
            for e in hari or []:
                if not isinstance(e, dict) or e.get("tp") is None:
                    continue
                slot.append(
                    {
                        "waktu_lokal": e.get("local_datetime"),
                        "waktu_utc": e.get("utc_datetime"),
                        "tp": e.get("tp"),  # curah hujan (mm) per slot, apa adanya
                        "cuaca": e.get("weather_desc"),
                    }
                )
    ringkas = {k: lokasi.get(k) for k in ("adm4", "desa", "kecamatan", "kotkab", "provinsi")}
    return ringkas, slot


def ambil_bmkg(base_url: str, adm4: str, transport: httpx.BaseTransport | None = None) -> dict[str, Any]:
    with httpx.Client(
        timeout=httpx.Timeout(20.0, connect=10.0),
        follow_redirects=True,
        headers={"Accept": "application/json", "User-Agent": "VULKARA/0.1 (hackathon)"},
        transport=transport,
    ) as h:
        r = h.get(f"{base_url}/publik/prakiraan-cuaca", params={"adm4": adm4})
        if r.status_code != 200:
            raise RuntimeError(f"BMKG prakiraan-cuaca adm4={adm4}: HTTP {r.status_code}")
        return r.json()


def hujan_contoh(langkah: int, sekarang: datetime) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """DATA CONTOH untuk mode simulasi. Nilai dibuat tim, bukan dari BMKG."""
    pola = [[0, 0.4, 1.2, 0, 0, 0.3, 0, 0], [0.2, 3.5, 8.0, 2.0, 0, 0, 1.1, 0], [1.0, 12.0, 26.5, 9.0, 2.0, 0, 0, 0]]
    nilai = pola[min(langkah, len(pola) - 1)]
    awal = sekarang.replace(minute=0, second=0, microsecond=0)
    slot = []
    for i, tp in enumerate(nilai):
        t = awal + timedelta(hours=3 * i)
        slot.append(
            {
                "waktu_lokal": (t + timedelta(hours=7)).strftime("%Y-%m-%d %H:%M:%S"),
                "waktu_utc": t.strftime("%Y-%m-%d %H:%M:%S"),
                "tp": tp,
                "cuaca": "[DATA CONTOH] Hujan" if tp else "[DATA CONTOH] Berawan",
            }
        )
    return {"desa": "Desa Contoh Hulu (SIMULASI)", "adm4": "SIMULASI"}, slot


def simpan_prakiraan(db: Session, g: Gunung, penyedia: str, lokasi: dict, slot: list[dict]) -> PrakiraanHujan:
    p = db.scalar(select(PrakiraanHujan).where(PrakiraanHujan.gunung_id == g.id))
    if p is None:
        p = PrakiraanHujan(gunung_id=g.id, penyedia=penyedia)
        db.add(p)
    p.penyedia = penyedia
    p.lokasi_json = json.dumps(lokasi, ensure_ascii=False)
    p.slot_json = json.dumps(slot, ensure_ascii=False)
    p.diambil_at = utcnow().replace(microsecond=0)
    db.commit()
    return p


def slot_mendatang(p: PrakiraanHujan | None, sekarang: datetime | None = None) -> list[dict[str, Any]]:
    if p is None:
        return []
    sekarang = sekarang or utcnow()
    hasil = []
    for sl in json.loads(p.slot_json or "[]"):
        t = _parse_iso(sl.get("waktu_utc"))
        if t is None:
            continue
        if sekarang - timedelta(hours=3) <= t <= sekarang + JENDELA_HUJAN:
            hasil.append(sl)
    return hasil


def prakiraan_dict(p: PrakiraanHujan | None, atur: PengaturanLahar | None) -> dict[str, Any] | None:
    if p is None:
        return None
    slot = slot_mendatang(p)
    ambang = atur.ambang_mm_3jam if atur else None
    for sl in slot:
        sl["melewati_ambang"] = bool(ambang is not None and _angka(sl.get("tp")) >= ambang)
    return {
        "penyedia": p.penyedia,
        "sumber": LABEL_CONTOH if p.penyedia == "contoh" else SUMBER_BMKG,
        "lokasi": json.loads(p.lokasi_json or "{}"),
        "diambil_at": iso(p.diambil_at),
        "slot": slot,
        "ambang_mm_3jam": ambang,
        "sumber_ambang": atur.sumber_ambang if atur else "",
        "catatan": "Nilai tp adalah curah hujan prakiraan per slot 3 jam, ditampilkan apa adanya. "
        "Perbandingan dengan ambang dihitung VULKARA; ambang ditetapkan BPBD, bukan PVMBG.",
    }


def _angka(x: Any) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------------------------------------------------
# Objek di alur sungai dan alasannya (semua alasan bersumber dari data terdaftar atau data resmi)
# ---------------------------------------------------------------------------------------------------------


@dataclass
class ObjekLahar:
    objek: Objek
    alasan: list[dict[str, Any]] = field(default_factory=list)
    lokasi: dict[str, Any] | None = None


def objek_relevan(db: Session, g: Gunung, versi: VersiRekomendasi | None) -> tuple[list[ObjekLahar], int]:
    """Objek yang ditandai untuk jendela lahar, dan jumlah objek lain pada gunung itu yang tidak ditandai."""
    teks = versi.teks_rekomendasi if versi else ""
    relevan: list[ObjekLahar] = []
    lain = 0
    for o in db.scalars(select(Objek).where(Objek.gunung_id == g.id, Objek.aktif.is_(True)).order_by(Objek.nama)):
        lokasi = cek_lokasi_dict(db.scalar(select(CekLokasi).where(CekLokasi.objek_id == o.id)))
        alasan: list[dict[str, Any]] = []
        if o.jenis in JENIS_ALUR_SUNGAI:
            alasan.append({"jenis": "jenis_objek", "teks": f"Jenis objek: {JENIS_OBJEK[o.jenis]} (didaftarkan supervisor)"})
        if o.sungai:
            disebut = kalimat_menyebut(teks, o.sungai)
            alasan.append({"jenis": "sungai", "teks": f"Berada di alur sungai {o.sungai} (didaftarkan supervisor)"})
            if disebut:
                alasan.append(
                    {
                        "jenis": "disebut_rekomendasi",
                        "teks": f"Sungai {o.sungai} disebut dalam rekomendasi PVMBG terbaru",
                        "kutipan": disebut,
                        "sumber": LABEL_CONTOH if g.sumber == "simulasi" else SUMBER_MAGMA,
                    }
                )
        if lokasi:
            v = lokasi.get("volcano") or {}
            if v and "lahar" in str(v.get("remark") or "").lower():
                alasan.append(
                    {
                        "jenis": "krb",
                        "teks": f"Titik objek berada di Kawasan Rawan Bencana {v.get('namobj') or ''} "
                        f"(indga {v.get('indga')}) menurut peta PVMBG",
                        "kutipan": [str(v.get("remark"))],
                        "sumber": lokasi.get("sumber"),
                    }
                )
            adv = lokasi.get("volcano_advisory") or {}
            if adv:
                alasan.append(
                    {
                        "jenis": "overlay",
                        "teks": f"Titik objek berada di overlay {adv.get('namobj') or 'pemodelan'} PVMBG (bukan zona KRB)",
                        "kutipan": [str(adv.get("remark") or "")],
                        "sumber": lokasi.get("sumber"),
                    }
                )
        if alasan:
            relevan.append(ObjekLahar(o, alasan, lokasi))
        else:
            lain += 1
    return relevan, lain


# ---------------------------------------------------------------------------------------------------------
# Jendela
# ---------------------------------------------------------------------------------------------------------


def jendela_aktif(db: Session, gunung_id: int, sekarang: datetime | None = None) -> JendelaLahar | None:
    sekarang = sekarang or utcnow()
    return db.scalar(
        select(JendelaLahar)
        .where(
            JendelaLahar.gunung_id == gunung_id,
            JendelaLahar.ditutup_at.is_(None),
            JendelaLahar.berakhir_at > sekarang,
        )
        .order_by(JendelaLahar.nomor.desc())
        .limit(1)
    )


def jendela_terakhir(db: Session, gunung_id: int) -> JendelaLahar | None:
    return db.scalar(
        select(JendelaLahar).where(JendelaLahar.gunung_id == gunung_id).order_by(JendelaLahar.nomor.desc()).limit(1)
    )


def pengaturan(db: Session, gunung_id: int) -> PengaturanLahar | None:
    return db.scalar(select(PengaturanLahar).where(PengaturanLahar.gunung_id == gunung_id))


def _pemicu_terpakai(db: Session, gunung_id: int) -> list[str]:
    return list(state.get(db, f"{KUNCI_PEMICU}:{gunung_id}", []))


def buka_atau_perpanjang(
    db: Session, g: Gunung, pemicu: dict[str, Any], sumber: str, aktor: Pengguna | None = None
) -> JendelaLahar | None:
    """Tambahkan pemicu ke jendela aktif (dan perpanjang), atau buka jendela baru. Pemicu yang sama tidak dipakai
    dua kali (kunci unik per gunung). Mengembalikan jendela, atau None bila pemicu sudah pernah dipakai."""
    sekarang = utcnow().replace(microsecond=0)
    terpakai = _pemicu_terpakai(db, g.id)
    kunci = pemicu["kunci"]
    if kunci in terpakai:
        return None
    atur = pengaturan(db, g.id)
    durasi = timedelta(hours=(atur.durasi_jam if atur else 24))
    pemicu = dict(pemicu, dicatat_at=iso(sekarang))
    j = jendela_aktif(db, g.id, sekarang)
    if j is None:
        akhir = jendela_terakhir(db, g.id)
        j = JendelaLahar(
            gunung_id=g.id,
            nomor=(akhir.nomor + 1) if akhir else 1,
            dibuka_at=sekarang,
            berakhir_at=sekarang + durasi,
            pemicu_json=json.dumps([pemicu], ensure_ascii=False),
            sumber=sumber,
        )
        db.add(j)
        db.flush()
        aksi = "jendela_lahar_dibuka"
    else:
        daftar = json.loads(j.pemicu_json or "[]")
        daftar.append(pemicu)
        j.pemicu_json = json.dumps(daftar, ensure_ascii=False)
        j.berakhir_at = max(j.berakhir_at, sekarang + durasi)
        db.flush()
        aksi = "jendela_lahar_diperpanjang"
    state.put(db, f"{KUNCI_PEMICU}:{g.id}", (terpakai + [kunci])[-300:], commit=False)
    audit.catat(
        db,
        aksi,
        "jendela_lahar",
        j.id,
        {
            "gunung": g.kode,
            "nomor": j.nomor,
            "pemicu": {k: v for k, v in pemicu.items() if k in ("jenis", "kunci", "ringkas", "sumber")},
            "berakhir_at": iso(j.berakhir_at),
        },
        aktor=aktor,
    )
    return j


def tutup_kedaluwarsa(db: Session) -> int:
    sekarang = utcnow()
    n = 0
    for j in db.scalars(
        select(JendelaLahar).where(JendelaLahar.ditutup_at.is_(None), JendelaLahar.berakhir_at <= sekarang)
    ):
        j.ditutup_at = j.berakhir_at
        j.alasan_tutup = "Berakhir otomatis: tidak ada pemicu baru selama durasi jendela. Ini bukan pernyataan aman."
        db.flush()
        audit.catat(db, "jendela_lahar_berakhir", "jendela_lahar", j.id, {"gunung": j.gunung.kode, "nomor": j.nomor})
        n += 1
    db.commit()
    return n


def tutup_manual(db: Session, j: JendelaLahar, catatan: str, p: Pengguna) -> None:
    j.ditutup_at = utcnow().replace(microsecond=0)
    j.alasan_tutup = f"Ditutup oleh {p.nama}: {catatan}"
    db.flush()
    audit.catat(
        db, "jendela_lahar_ditutup", "jendela_lahar", j.id, {"gunung": j.gunung.kode, "nomor": j.nomor, "catatan": catatan}, aktor=p
    )


def gunung_dengan_objek_relevan(db: Session, s: Settings) -> list[Gunung]:
    hasil = []
    for g in db.scalars(select(Gunung).where(Gunung.sumber == s.mode_data).order_by(Gunung.nama)):
        rel, _ = objek_relevan(db, g, None)
        if rel:
            hasil.append(g)
    return hasil


def evaluasi(db: Session, s: Settings, laporan_baru: list[int]) -> int:
    """Buka/perpanjang jendela dari pemicu baru, lalu tutup jendela yang kedaluwarsa. Mengembalikan jumlah pemicu."""
    from .magma.ingest import versi_terbaru

    n = 0
    sumber = s.mode_data
    # 1) Getaran Banjir pada laporan VAR baru (data resmi MAGMA).
    for lid in laporan_baru:
        lap = db.get(LaporanVar, lid)
        if lap is None:
            continue
        kal = kalimat_getaran_banjir(json.loads(lap.gempa_json or "[]"))
        if not kal:
            continue
        g = lap.gunung
        rel, _ = objek_relevan(db, g, versi_terbaru(db, g.id))
        if not rel:
            continue  # tidak ada objek di alur sungai yang terdaftar: tidak ada yang perlu ditinjau
        if buka_atau_perpanjang(
            db,
            g,
            {
                "jenis": "getaran_banjir",
                "kunci": f"var:{lap.noticenumber}",
                "ringkas": "Laporan PVMBG mencatat Getaran Banjir",
                "kutipan": kal,
                "periode": lap.periode,
                "url_magma": lap.url_magma,
                "sumber": LABEL_CONTOH if sumber == "simulasi" else f"{SUMBER_MAGMA} (laporan VAR)",
            },
            sumber,
        ):
            n += 1
    # 2) Prakiraan hujan melewati ambang yang ditetapkan BPBD (di luar MAGMA, berlabel).
    for atur in db.scalars(select(PengaturanLahar).where(PengaturanLahar.ambang_mm_3jam.is_not(None))):
        g = db.get(Gunung, atur.gunung_id)
        if g is None or g.sumber != sumber:
            continue
        p = db.scalar(select(PrakiraanHujan).where(PrakiraanHujan.gunung_id == g.id))
        lewat = [sl for sl in slot_mendatang(p) if _angka(sl.get("tp")) >= atur.ambang_mm_3jam]
        if not lewat:
            continue
        rel, _ = objek_relevan(db, g, versi_terbaru(db, g.id))
        if not rel:
            continue
        pertama = lewat[0]
        if buka_atau_perpanjang(
            db,
            g,
            {
                "jenis": "prakiraan_hujan",
                "kunci": f"hujan:{p.penyedia}:{pertama.get('waktu_utc')}",
                "ringkas": f"Prakiraan hujan {pertama.get('tp')} mm per 3 jam, ambang BPBD {atur.ambang_mm_3jam} mm",
                "slot": pertama,
                "sumber_ambang": atur.sumber_ambang,
                "sumber": LABEL_CONTOH if p.penyedia == "contoh" else SUMBER_BMKG,
            },
            sumber,
        ):
            n += 1
    db.commit()
    tutup_kedaluwarsa(db)
    return n


def putaran(db: Session, s: Settings, client: Any, laporan_baru: list[int]) -> dict[str, Any]:
    """Dipanggil penarik setelah status tersimpan. Tiap langkah berdiri sendiri: satu gagal, yang lain tetap jalan."""
    galat: list[str] = []
    hasil: dict[str, Any] = {"letusan_baru": 0, "cek_lokasi": 0, "prakiraan": 0, "pemicu": 0}
    sumber = s.mode_data

    if hasattr(client, "ambil_letusan"):
        try:
            hasil["letusan_baru"] = simpan_letusan(db, client.ambil_letusan(), sumber)
        except Exception as e:  # noqa: BLE001
            galat.append(f"VEN: {type(e).__name__}: {e}"[:300])

    if hasattr(client, "cek_lokasi"):
        for o in objek_perlu_cek_lokasi(db, s):
            try:
                simpan_cek_lokasi(db, o, client.cek_lokasi(o.lat, o.lon), sumber)
                hasil["cek_lokasi"] += 1
            except Exception as e:  # noqa: BLE001
                galat.append(f"Cek lokasi objek {o.id}: {type(e).__name__}: {e}"[:300])
                break

    try:
        hasil["prakiraan"] = tarik_hujan(db, s, client)
    except Exception as e:  # noqa: BLE001
        galat.append(f"Hujan: {type(e).__name__}: {e}"[:300])

    try:
        hasil["pemicu"] = evaluasi(db, s, laporan_baru)
    except Exception as e:  # noqa: BLE001
        db.rollback()
        galat.append(f"Evaluasi: {type(e).__name__}: {e}"[:300])

    state.put(db, KUNCI_GALAT, {"waktu": iso(utcnow()), "pesan": galat} if galat else None)
    return hasil


def tarik_hujan(db: Session, s: Settings, client: Any, transport: httpx.BaseTransport | None = None) -> int:
    """Simulasi: DATA CONTOH tiap putaran. Live: BMKG hanya bila LAHAR_HUJAN_SUMBER=bmkg, per gunung yang punya
    kode adm4 hulu, paling sering tiap LAHAR_HUJAN_INTERVAL_SECONDS."""
    sekarang = utcnow()
    n = 0
    daftar = list(db.scalars(select(PengaturanLahar)))
    if s.simulasi:
        langkah = client.langkah(db) if hasattr(client, "langkah") else 0
        for atur in daftar:
            g = db.get(Gunung, atur.gunung_id)
            if g is not None and g.sumber == "simulasi":
                lokasi, slot = hujan_contoh(langkah, sekarang)
                simpan_prakiraan(db, g, "contoh", lokasi, slot)
                n += 1
        return n
    if s.lahar_hujan_sumber != "bmkg":
        return 0
    terakhir = _parse_iso(state.get(db, KUNCI_HUJAN))
    if terakhir and (sekarang - terakhir).total_seconds() < s.lahar_hujan_interval_seconds:
        return 0
    state.put(db, KUNCI_HUJAN, iso(sekarang))
    for atur in daftar:
        g = db.get(Gunung, atur.gunung_id)
        if g is None or g.sumber != "live" or not atur.adm4_hulu:
            continue
        lokasi, slot = parse_bmkg(ambil_bmkg(s.bmkg_base_url, atur.adm4_hulu, transport))
        simpan_prakiraan(db, g, "bmkg", lokasi, slot)
        n += 1
    return n


# ---------------------------------------------------------------------------------------------------------
# Bentuk keluaran
# ---------------------------------------------------------------------------------------------------------


def jendela_dict(j: JendelaLahar | None, sekarang: datetime | None = None) -> dict[str, Any] | None:
    if j is None:
        return None
    sekarang = sekarang or utcnow()
    aktif = j.ditutup_at is None and j.berakhir_at > sekarang
    return {
        "id": j.id,
        "nomor": j.nomor,
        "aktif": aktif,
        "dibuka_at": iso(j.dibuka_at),
        "berakhir_at": iso(j.berakhir_at),
        "ditutup_at": iso(j.ditutup_at),
        "alasan_tutup": j.alasan_tutup or None,
        "pemicu": json.loads(j.pemicu_json or "[]"),
    }


def laporan_dict(lap: LaporanVar | None) -> dict[str, Any] | None:
    if lap is None:
        return None
    gempa = json.loads(lap.gempa_json or "[]")
    return {
        "noticenumber": lap.noticenumber,
        "periode": lap.periode,
        "periode_akhir": iso(lap.periode_akhir),
        "klimatologi": lap.klimatologi,
        "getaran_banjir": kalimat_getaran_banjir(gempa),
        "url_magma": lap.url_magma,
        "diambil_at": iso(lap.diambil_at),
        "sumber": LABEL_CONTOH if lap.sumber == "simulasi" else f"{SUMBER_MAGMA} (laporan VAR)",
    }


def laporan_terakhir(db: Session, gunung_id: int) -> LaporanVar | None:
    return db.scalar(
        select(LaporanVar)
        .where(LaporanVar.gunung_id == gunung_id)
        .order_by(LaporanVar.periode_akhir.desc().nulls_last(), LaporanVar.id.desc())
        .limit(1)
    )


def keputusan_lahar_dict(k: KeputusanLahar, dengan_catatan: bool = True) -> dict[str, Any]:
    d = {
        "id": k.id,
        "objek_id": k.objek_id,
        "jendela_id": k.jendela_id,
        "jendela_nomor": k.jendela.nomor,
        "tindakan": k.tindakan,
        "tindakan_label": TINDAKAN[k.tindakan],
        "diputuskan_at": iso(k.diputuskan_at),
        "oleh": k.pengguna.nama,
    }
    if dengan_catatan:
        d["catatan"] = k.catatan
    return d


def keputusan_untuk(db: Session, objek_id: int, jendela_id: int) -> KeputusanLahar | None:
    return db.scalar(
        select(KeputusanLahar)
        .where(KeputusanLahar.objek_id == objek_id, KeputusanLahar.jendela_id == jendela_id)
        .order_by(KeputusanLahar.id.desc())
        .limit(1)
    )
