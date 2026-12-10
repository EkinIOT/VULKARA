import pytest
from sqlalchemy import select, text, update

from app.audit import append_audit, verifikasi_rantai
from app.ingest import hash_isi, ingest_snapshots
from app.magma_client import MagmaNotConfigured, MagmaRateLimited, MockMagmaClient, PollGuard, Snapshot, LiveMagmaClient
from app.models import AuditLog, VersiRekomendasi, utcnow


def _snap(level=2, teks="Tidak mendekati kawah.", kode="X1"):
    return Snapshot(kode=kode, nama="Gunung X", wilayah="W", level=level, rekomendasi=teks, dipublikasikan_pada=None)


def test_hash_mengabaikan_spasi_akhir_dan_jenis_baris():
    assert hash_isi(2, "a\r\nb  \n") == hash_isi(2, "a\nb")
    assert hash_isi(2, "a") != hash_isi(3, "a")


def test_ingest_versi_baru_hanya_saat_isi_berubah(app, settings):
    sf = app.state.session_factory
    sec = settings.app_secret_key
    with sf() as db:
        h1 = ingest_snapshots(db, [_snap()], secret=sec, sumber="mock")
        h2 = ingest_snapshots(db, [_snap()], secret=sec, sumber="mock")
        h3 = ingest_snapshots(db, [_snap(level=3)], secret=sec, sumber="mock")
        assert h1.versi_baru == ["X1"] and h2.tidak_berubah == ["X1"] and h3.versi_baru == ["X1"]
        nomor = [v.nomor for v in db.scalars(select(VersiRekomendasi).order_by(VersiRekomendasi.nomor))]
        assert nomor == [1, 2]
        assert verifikasi_rantai(db, sec).jumlah == 2  # satu entri per versi baru


def test_ingest_melewati_data_tidak_valid(app, settings):
    with app.state.session_factory() as db:
        h = ingest_snapshots(db, [_snap(level=9), _snap(teks="   ", kode="X2")], secret=settings.app_secret_key, sumber="mock")
        assert sorted(h.dilewati) == ["X1", "X2"]
        assert db.scalar(select(VersiRekomendasi)) is None


def test_dicek_pada_maju_saat_tidak_berubah(app, settings):
    sec = settings.app_secret_key
    with app.state.session_factory() as db:
        t1 = utcnow()
        ingest_snapshots(db, [_snap()], secret=sec, sumber="mock", now=t1)
        from datetime import timedelta

        ingest_snapshots(db, [_snap()], secret=sec, sumber="mock", now=t1 + timedelta(minutes=5))
        v = db.scalar(select(VersiRekomendasi))
        assert v.diambil_pada == t1 and v.dicek_pada == t1 + timedelta(minutes=5)


def test_rantai_audit_valid_dan_terdeteksi_jika_diubah(app, settings):
    sec = settings.app_secret_key
    with app.state.session_factory() as db:
        for i in range(3):
            append_audit(db, secret=sec, aksi="uji", aktor="t", detail={"i": i})
        db.commit()
        assert verifikasi_rantai(db, sec).valid
        assert not verifikasi_rantai(db, "kunci-lain").valid
        # Pemalsuan langsung di basis data diblokir trigger.
        with pytest.raises(Exception):
            db.execute(text("UPDATE audit_log SET aktor='x' WHERE id=2"))
        db.rollback()
        with pytest.raises(Exception):
            db.execute(text("DELETE FROM audit_log WHERE id=1"))
        db.rollback()


def test_orm_menolak_ubah_dan_hapus_audit(app, settings):
    with app.state.session_factory() as db:
        r = append_audit(db, secret=settings.app_secret_key, aksi="uji", aktor="t")
        db.commit()
        r.aktor = "lain"
        with pytest.raises(RuntimeError):
            db.commit()
        db.rollback()
        db.delete(db.get(AuditLog, r.id))
        with pytest.raises(RuntimeError):
            db.commit()


def test_pemalsuan_lewat_trigger_dilepas_tetap_terdeteksi(app, settings):
    sec = settings.app_secret_key
    with app.state.session_factory() as db:
        for i in range(3):
            append_audit(db, secret=sec, aksi="uji", aktor="t", detail={"i": i})
        db.commit()
        db.execute(text("DROP TRIGGER audit_log_no_update"))
        db.execute(text("UPDATE audit_log SET aktor='palsu' WHERE id=2"))
        db.commit()
        hasil = verifikasi_rantai(db, sec)
        assert not hasil.valid and hasil.baris_rusak == 2


def test_pollguard_batas():
    t = [0.0]
    g = PollGuard(3, 3600, clock=lambda: t[0])
    g.before_poll()
    t[0] = 2.9
    with pytest.raises(MagmaRateLimited):
        g.before_poll()
    t[0] = 3.1
    g.before_poll()
    assert g.may_login() is True
    t[0] = 1000
    assert g.may_login() is False
    t[0] = 3700
    assert g.may_login() is True
    # Nilai di bawah batas aturan dinaikkan ke batas.
    g2 = PollGuard(1, 10, clock=lambda: t[0])
    assert g2._min_poll == 3 and g2._min_login == 3600


def test_live_client_tidak_mengarang_endpoint():
    g = PollGuard()
    with pytest.raises(MagmaNotConfigured):
        LiveMagmaClient("", "", "", g).fetch()
    with pytest.raises(MagmaNotConfigured) as e:
        LiveMagmaClient("https://x", "u", "p", g).fetch()
    assert "API-BELUM-TERVERIFIKASI" in str(e.value)


def test_mock_langkah_dibatasi(settings):
    c = MockMagmaClient(settings.mock_fixture, lambda: 99)
    assert {s.kode for s in c.fetch()} == {"GC-A", "GC-B", "GC-C"}
