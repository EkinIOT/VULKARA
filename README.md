# VULKARA

Alat tindak lanjut rekomendasi PVMBG untuk BPBD, desa, dan pengelola pendakian. Dibuat untuk MAGMA API Hackathon 2026.

Ketika rekomendasi di MAGMA berubah, VULKARA menandai jalur dan desa yang perlu ditinjau, petugas memutuskan, dan sistem mencatat siapa yang sudah dan belum bertindak. VULKARA tidak memprediksi, tidak mengubah status resmi, dan bukan kanal peringatan resmi PVMBG.

## Status

Lima fitur utama sudah berjalan dengan **data simulasi** (gunung fiktif):

| Fitur | Yang sudah ada |
| --- | --- |
| 1. Penarik data MAGMA | Penarik berkala, hash isi, versi, cache, batas jeda 3 detik dan login satu kali per jam. Mode `mock` memakai fixture fiktif. Klien `live` belum ditulis karena dokumentasi API baru diberikan setelah akses disetujui. |
| 2. Antrean tinjau otomatis | Versi baru membuat semua objek pada gunung itu kembali berstatus "perlu ditinjau". |
| 3. Keputusan per objek | Tindakan dan catatan wajib, terikat pada versi yang ditinjau. Perbandingan versi per kata hanya menandai bagian yang berbeda. |
| 4. Rekam jejak | Log hanya bisa ditambah. Tiap baris memuat HMAC yang mengikat baris sebelumnya, dan keutuhan rantai dicek setiap halaman dimuat. |
| 5. Halaman publik dan QR | Teks rekomendasi apa adanya, waktu publikasi dan pengambilan, peringatan data usang, kode QR. Hanya membaca cache, tidak memanggil MAGMA per kunjungan. |

Belum ada: fitur tambahan (rantai kabar, isolasi jalur, mode latihan, manifes offline, gerbang booking), klien MAGMA live, dan HTTPS (dipasang di hosting). Halaman Rantai kabar masih contoh tampilan berlabel.

## Struktur

```
backend/
  app/
    main.py          aplikasi FastAPI, header keamanan, cek asal permintaan
    config.py        konfigurasi dari variabel lingkungan
    models.py        tabel dan pencegahan ubah atau hapus audit
    magma_client.py  klien mock dan live, PollGuard
    ingest.py        hash, versi baru, entri audit
    scheduler.py     penarikan berkala
    services.py      antrean, perbandingan versi, keputusan
    audit.py         rantai HMAC dan verifikasi
    security.py      PIN (argon2), sesi, pembatas percobaan masuk
    api/             rute publik, auth, petugas
    cli.py           init-db, ingest, seed-demo, buat-user
    fixtures/        magma_mock.json (fiktif)
  tests/             pytest
web/                 tampilan statis, dilayani oleh backend
.env.example         daftar variabel lingkungan (tanpa nilai)
```

## Menjalankan (demo lokal)

Perlu Python 3.11 atau lebih baru. Di Windows, jika `python3` tidak dikenali, pakai `py` atau pasang Python dari python.org.

PowerShell:

```
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
py -m app.cli seed-demo
py -m uvicorn app.main:app_factory --factory --port 8000
```

bash:

```
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m app.cli seed-demo
python -m uvicorn app.main:app_factory --factory --port 8000
```

`seed-demo` membuat data fiktif dan dua akun demo. PIN acak dicetak sekali di terminal dan tidak disimpan di berkas mana pun. Buka http://localhost:8000 (halaman publik) dan http://localhost:8000/masuk.html (petugas). Halaman harus dibuka lewat server ini, bukan dengan membuka berkas HTML langsung.

Untuk mendemokan perubahan rekomendasi, masuk sebagai supervisor lalu klik "Terapkan perubahan berikutnya" di halaman Antrean tinjau.

Akun asli dibuat dengan `python -m app.cli buat-user --nama "..." --hp 08... --peran petugas` (PIN diminta lewat prompt tersembunyi, 6 sampai 12 angka).

## Tes

```
pip install -r requirements-dev.txt
python -m pytest
```

Pemindaian dependensi: `pip install pip-audit` lalu `pip-audit -r requirements.txt`.

## Variabel lingkungan

Lihat `.env.example`. Yang penting:

- `APP_ENV`: `dev` (default) atau lainnya. Di luar `dev`, `APP_SECRET_KEY` wajib diisi dan cookie sesi memakai flag Secure.
- `APP_SECRET_KEY`: kunci HMAC rekam jejak. Mengganti kunci membuat rantai lama tidak lolos verifikasi.
- `MAGMA_MODE`: `mock` atau `live`. Bawaannya `mock` hanya saat `APP_ENV=dev`. Di luar dev bawaannya `live`, dan `mock` ditolak kecuali `ALLOW_MOCK_DEMO=true` (demo berlabel SIMULASI).
- `MAGMA_BASE_URL`, `MAGMA_APP_ID`, `MAGMA_SECRET_KEY`: hanya di server, tidak pernah di repositori, klien, atau log.
- `PUBLIC_BASE_URL`: alamat yang dikodekan di QR. Isi saat di-hosting.
- `DATABASE_URL`: kosong berarti SQLite lokal. Postgres dimungkinkan, tetapi driver dan lisensinya perlu dicek dulu.

## Aturan lomba yang dijaga

- Panggilan MAGMA hanya dari backend. Batas jeda 3 detik dan login satu kali per jam ditegakkan di `PollGuard` dan tidak bisa dikonfigurasi di bawah batas.
- Halaman publik hanya membaca cache.
- Setiap halaman memuat sumber (MAGMA Indonesia, PVMBG), waktu dipublikasikan dan diperbarui, dan pernyataan bukan kanal peringatan resmi.
- Teks rekomendasi tampil apa adanya. Keputusan petugas dipisah dan berlabel bukan informasi PVMBG. Catatan internal tidak pernah tampil di halaman publik.
- Data usang diberi peringatan. Tidak ada klaim "aman" dan tidak ada logo PVMBG, Badan Geologi, atau ESDM.
- Tidak ada unggah tanpa login dan tidak ada fungsi admin tanpa login.

## Keamanan

- PIN di-hash dengan argon2. Sesi memakai token acak yang disimpan ter-hash, cookie HttpOnly dan SameSite=Strict, kedaluwarsa 12 jam.
- Lima percobaan masuk gagal memblokir sementara (per nomor dan per alamat IP), dihitung di memori per proses.
- Permintaan yang mengubah data harus berasal dari asal yang sama (cek header Origin).
- Semua isian divalidasi di server dengan skema ketat. Catatan disimpan apa adanya dan ditampilkan lewat `textContent`.
- Content Security Policy ketat (`script-src 'self'`, tanpa inline), tanpa CDN dan tanpa font eksternal.
- Petugas hanya melihat dan memutuskan objek pada gunung yang menjadi cakupannya. Hanya supervisor yang boleh mendaftarkan objek dan menampilkan tindakan di halaman publik.
- Batasan yang diketahui: pembatas percobaan masuk tidak dibagi antar proses, dan HTTPS harus dipasang di hosting.

## Dependensi dan lisensi

fastapi (MIT), uvicorn (BSD-3), SQLAlchemy (MIT), argon2-cffi (MIT), segno (BSD-3), httpx (BSD-3), pytest (MIT, hanya pengembangan).

## Palet warna

Diambil dari logo. Skala lengkap dan catatan kontras ada di `web/css/tokens.css`.

| Token | Hex | Pemakaian |
| --- | --- | --- |
| ink-900 | #22292B | latar header dan footer, teks utama |
| paper-100 | #F4F1EB | latar halaman |
| ember-500 | #D46B42 | aksen, indikator level (bukan teks kecil) |
| ember-700 | #A94A25 | tautan dan tombol utama |

## Lisensi

Belum ditetapkan. Hak ekonomi karya lomba dialihkan ke PVMBG, jadi tanyakan ke panitia sebelum memilih lisensi atau membuka repositori ini.

## Dokumen untuk pengumpulan

- `docs/KOMPONEN.md`: daftar komponen (nama, versi, sumber, lisensi) dan hasil pemindaian kerentanan.
- `docs/PENJELASAN-KODE.md`: penjelasan kode, keputusan desain, batasan, dan pernyataan penggunaan asisten AI.
- `backend/requirements.lock.txt`: versi persis seluruh dependensi runtime.
