# Penjelasan kode VULKARA

Untuk persiapan presentasi finalis. Ketentuan Teknis 9 mewajibkan tim bisa menjelaskan setiap bagian kode. Dokumen ini urut dari gambaran besar ke tiap berkas, lalu daftar pertanyaan yang mungkin diajukan juri.

## 1. Gambaran besar

```
Peramban (web/, HTML+CSS+JS biasa)
      |  fetch ke /api/... (satu alamat yang sama)
      v
FastAPI (backend/app/main.py)
  |-- /api/publik/*   tanpa login, hanya membaca cache
  |-- /api/auth/*     masuk dan keluar
  |-- /api/...        khusus petugas (antrean, keputusan, audit)
      |
      v
SQLAlchemy -> SQLite (atau Postgres lewat DATABASE_URL)

Latar belakang (scheduler.py):
  MAGMA --(PollGuard)--> magma_client --> ingest --> basis data
```

Satu aturan utama: peramban tidak pernah memanggil MAGMA. Hanya backend yang memanggil, lewat `PollGuard`, lalu menyimpan hasilnya. Halaman publik membaca simpanan itu (cache).

## 2. Alur satu perubahan rekomendasi

1. `scheduler.py` memanggil `jalankan_sekali` tiap interval (bawaan 300 detik).
2. `PollGuard.before_poll()` menolak panggilan kalau jedanya kurang dari 3 detik.
3. `magma_client.fetch()` mengembalikan daftar `Snapshot` (kode gunung, level, teks rekomendasi, waktu terbit).
4. `ingest.py` menghitung hash SHA-256 dari `{level, teks}` yang sudah dinormalkan (akhir baris diseragamkan, spasi pinggir dibuang).
   - Hash sama dengan versi terakhir: hanya kolom `dicek_pada` yang diperbarui. Tidak ada versi baru.
   - Hash beda: dibuat `VersiRekomendasi` baru dengan nomor naik satu, dan satu baris audit "versi_baru" dengan aktor "sistem".
   - Snapshot tidak valid (level di luar 1 sampai 4, teks kosong, kode kosong) dilewati.
5. Status "perlu ditinjau" tidak disimpan sebagai kolom. Ia dihitung: sebuah objek perlu ditinjau bila versi terbaru gunungnya belum punya keputusan untuk objek itu (`services.susun_antrean`). Karena itu tidak ada status yang bisa tertinggal salah.
6. Petugas membuka objek, melihat perbandingan kata per kata antara versi lama dan baru (`diff_kata`), lalu mengisi keputusan dan catatan (`catat_keputusan`). Keputusan dan baris audit ditulis dalam satu transaksi.

## 3. Berkas demi berkas (backend/app)

**config.py**
Membaca variabel lingkungan dan `.env`. Batas aturan lomba di-clamp di sini: jeda polling minimal 3 detik, login minimal 3600 detik, berapa pun nilai yang diisi. Di luar `APP_ENV=dev`, `APP_SECRET_KEY` wajib ada, bawaan `MAGMA_MODE` adalah `live`, dan `mock` ditolak kecuali `ALLOW_MOCK_DEMO=true`. Tujuannya data simulasi tidak bisa tampil sebagai data MAGMA tanpa disengaja.

**db.py dan models.py**
Tabel: `Gunung`, `VersiRekomendasi`, `Objek`, `User`, `Keputusan`, `Sesi`, `AuditLog`, `AppState`. `UTCDateTime` memaksa semua waktu bermuatan zona dan disimpan dalam UTC. `AuditLog` dilindungi dua lapis dari ubah dan hapus: pemicu (trigger) di SQLite dan penjaga di ORM.

**audit.py**
Rekam jejak berantai. Tiap baris menyimpan `hash_prev` (hash baris sebelumnya) dan `hash` = HMAC-SHA256 atas isi baris plus `hash_prev`, dengan kunci `APP_SECRET_KEY`. `verifikasi_rantai` menghitung ulang dari awal. Kalau satu baris diubah, baris itu dan semua setelahnya tidak lolos. Batasnya: tanpa kunci, pelaku tidak bisa membuat rantai palsu yang lolos, tetapi pemegang kunci bisa. Ini bukti kerusakan (tamper-evident), bukan bukti tak-bisa-diubah.

**magma_client.py**
- `Snapshot`: bentuk data yang dipakai seluruh aplikasi.
- `PollGuard`: penegak batas 3 detik antar panggilan dan satu login per jam, aman antar-thread (memakai lock).
- `MockMagmaClient`: membaca data fiktif `fixtures/magma_mock.json`, tiga langkah, berlabel SIMULASI.
- `LiveMagmaClient`: sengaja belum diisi. Dokumentasi API MAGMA baru diberikan setelah akses disetujui, jadi tidak ada alamat atau format yang ditebak. Statusnya `[API-BELUM-TERVERIFIKASI]`.

**ingest.py**
Dijelaskan di bagian 2. Hash dibuat dari isi yang dinormalkan supaya perbedaan spasi atau akhir baris tidak dianggap perubahan.

**scheduler.py**
Satu tugas asyncio di dalam `lifespan` FastAPI. Panggilan sinkron dijalankan lewat `asyncio.to_thread` supaya tidak memblokir server. Bila gagal, jeda berikutnya naik dua kali lipat sampai batas satu jam (backoff), dan loop tidak mati karena satu kegagalan.

**services.py**
Aturan bisnis: antrean, diff, keputusan, pendaftaran objek.
- Catatan wajib 1 sampai 2000 karakter.
- Petugas yang dibatasi ke satu gunung tidak bisa melihat objek gunung lain. Responsnya sengaja "tidak ditemukan", bukan "dilarang", supaya keberadaan objek tidak bocor.
- `tampil_publik` hanya boleh diatur supervisor, dan bawaannya `False`.
- `diff_kata` memakai `difflib` dan hanya menandai bagian yang sama, dihapus, dan ditambah. Ia tidak menafsirkan isi teks.

**security.py**
- PIN 6 sampai 12 angka, di-hash dengan Argon2id (`argon2-cffi`). Nomor HP dinormalkan ke format +62.
- Ada `DUMMY_HASH` supaya login dengan nomor yang tidak terdaftar memakan waktu yang sama dengan nomor terdaftar (mencegah menebak nomor dari waktu respons).
- Token sesi dibuat acak 32 byte. Yang disimpan di basis data hanya hash SHA-256 token, jadi bocornya basis data tidak membocorkan sesi aktif.
- `PembatasGagal`: 5 kegagalan per 15 menit, dihitung per nomor HP dan per alamat IP. Disimpan di memori proses, jadi kalau server dijalankan dengan banyak proses, batasnya per proses. Ini catatan batasan.

**deps.py**
Dependensi FastAPI: `user_wajib` (401 bila belum masuk) dan `supervisor_wajib` (403 bila bukan supervisor). Setiap endpoint petugas memakai salah satunya.

**schemas.py**
Model Pydantic untuk input dengan `extra=forbid`: field yang tidak dikenal ditolak, bukan diabaikan.

**api/publik.py**
`/meta` mengembalikan sumber, catatan bukan kanal resmi, waktu terbit, waktu diambil, waktu dicek, dan `batas_usang_detik`. `/gunung` menghitung penanda `usang` per gunung (waktu cek terakhir lebih lama dari `CACHE_MAX_AGE_SECONDS`, bawaan 1800 detik), dan frontend menampilkan peringatan bahwa data tidak boleh dibaca sebagai kondisi saat ini (Ketentuan Teknis 8.4). `/gunung` hanya mengembalikan teks rekomendasi apa adanya dan keputusan yang ditandai `tampil_publik`. Catatan internal tidak pernah ikut. `/qr.svg` membuat QR dari `PUBLIC_BASE_URL`.

**api/auth.py**
Login, logout, dan `/me`. Cookie sesi: HttpOnly, SameSite=Strict, Secure di luar dev.

**api/petugas.py**
Antrean, diff, keputusan, pendaftaran objek, audit, dan `/dev/maju` (hanya mode mock dan hanya supervisor, untuk mendemokan perubahan).

**main.py**
`create_app` merangkai semuanya. `KeamananMiddleware` menambahkan header: CSP ketat, `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, dan `Cache-Control: no-store` untuk `/api`. Permintaan yang mengubah data ditolak bila header `Origin` tidak sama dengan `Host` (perlindungan CSRF tambahan di luar SameSite). Folder `web/` dilayani sebagai berkas statis setelah rute `/api`, jadi satu alamat untuk semuanya.

**cli.py**
`init-db`, `ingest` (sekali tarik), `seed-demo` (hanya dev dan mock, PIN acak dicetak sekali ke terminal dan tidak disimpan), `buat-user`.

## 4. Frontend (web/)

Tanpa kerangka kerja, tanpa CDN, tanpa font luar. Semua data dari API dimasukkan lewat `textContent` (fungsi `el()` di `ui.js`), tidak pernah `innerHTML`, jadi teks dari sumber mana pun tidak bisa menyisipkan elemen atau skrip. CSP `script-src 'self'` menjadi lapis kedua. `api.js` adalah klien fetch satu alamat; kalau petugas mendapat 401, ia dialihkan ke halaman masuk. `layout.js` mengisi footer wajib (sumber, waktu, bukan kanal resmi) dari `/api/publik/meta`.

## 5. Pengujian

- `backend/tests`: 25 tes pytest (ingest dan hash, rantai audit dan deteksi perubahan, login dan pembatasan, hak akses per peran dan per gunung, keputusan, endpoint publik tidak membocorkan catatan, aturan mode live).
- Uji ujung ke ujung dengan Playwright dijalankan di luar repositori terhadap server sungguhan: alur masuk, keputusan, XSS, cookie, tampilan 390 px.
- `pip-audit -r backend/requirements.lock.txt`: tidak ada kerentanan yang diketahui.

## 6. Keputusan desain dan alasannya

| Keputusan | Alasan |
|---|---|
| Teks rekomendasi tampil apa adanya | Ketentuan Teknis 8.2 dan 8.3, Peraturan 10.6 |
| Tidak ada kata "aman" | Tidak ada sumber resmi untuk klaim itu, dan bisa menyesatkan |
| Tidak ada notifikasi ke warga | Bukan kanal peringatan resmi (8.1). Pesan salah, telat, atau hilang berisiko, dan butuh data pribadi |
| Keputusan oleh manusia | Aplikasi hanya menandai "perlu ditinjau" |
| Audit append-only berantai | Pertanggungjawaban: siapa sudah dan belum bertindak, dan bisa dibuktikan tidak diubah diam-diam |
| Status "perlu ditinjau" dihitung, bukan disimpan | Tidak ada keadaan yang bisa tidak sinkron |
| Mode live bawaan di luar dev | Data simulasi tidak boleh tampil sebagai data MAGMA (8.6) |

## 7. Batasan yang perlu diakui

- Klien MAGMA live belum diimplementasikan karena dokumentasi API belum tersedia. Seluruh alur diuji dengan data simulasi.
- Pembatas login di memori proses. Untuk banyak proses perlu penyimpanan bersama.
- Halaman "Rantai kabar" masih contoh tampilan berlabel, belum terhubung ke data.
- Ingest membandingkan teks dan level. Ia tidak memahami isi rekomendasi. Tinjauan makna tetap oleh petugas.
- Belum ada hosting HTTPS. Demo daring wajib HTTPS (Ketentuan Teknis 7).

## 8. Pertanyaan yang mungkin diajukan juri

1. **Apakah aplikasi ini mengubah atau menafsirkan status gunung?**
   Tidak. Level dan teks rekomendasi disimpan dan ditampilkan apa adanya. Yang kami tambahkan hanya penanda "perlu ditinjau" untuk objek yang didaftarkan petugas dan catatan keputusan manusia yang berlabel bukan informasi PVMBG.

2. **Bagaimana kalian menjamin batas panggilan API?**
   `PollGuard` di satu tempat, semua pemanggil lewat `jalankan_sekali`. Konfigurasi di bawah batas dinaikkan otomatis oleh `config.py`. Ada tesnya.

3. **Di mana kredensial MAGMA disimpan?**
   Hanya di variabel lingkungan server. `.env` ada di `.gitignore`, `.env.example` kosong, dan tidak ada kode klien yang membaca kredensial.

4. **Apa yang terjadi kalau data MAGMA usang atau API mati?**
   Halaman publik menampilkan waktu pembaruan terakhir dan server menandai data usang setelah `CACHE_MAX_AGE_SECONDS`, lalu halaman menampilkan peringatan. Loop penarikan memakai backoff dan tidak mati.

5. **Bagaimana kalian tahu rekam jejak tidak diubah?**
   Rantai HMAC. `verifikasi_rantai` dijalankan setiap halaman audit dibuka dan hasilnya ditampilkan. Ditambah pemicu basis data yang menolak UPDATE dan DELETE.

6. **Mengapa tidak memakai kerangka frontend?**
   Supaya seluruh kode bisa dijelaskan, tanpa langkah build dan tanpa dependensi sisi klien yang perlu dicek lisensi dan kerentanannya. CSP ketat bisa dipertahankan.

7. **Mengapa SQLite?**
   Cukup untuk beban satu instansi dan nol konfigurasi. `DATABASE_URL` memungkinkan Postgres. Driver dan lisensinya dicek dulu sebelum dipakai.

8. **Apakah AI dipakai membuat kode?**
   Ya, Claude (Anthropic) dipakai untuk membantu merancang dan menulis kode backend, tampilan, tes, dan dokumentasi. Tim bertanggung jawab penuh atas kode, dan dokumen ini disusun agar tim bisa menjelaskannya.

## 9. Pernyataan penggunaan asisten AI (untuk dokumentasi pengumpulan)

Asisten AI yang digunakan: Claude (Anthropic). Kegunaan: membantu merancang arsitektur, menulis dan menguji kode backend dan frontend, menyusun dokumentasi, dan meninjau kesesuaian dengan aturan lomba. Seluruh keluaran ditinjau tim, dan tim bertanggung jawab atas kebenaran, keamanan, dan lisensi kode.
