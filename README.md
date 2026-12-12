# VULKARA

**Dari rekomendasi PVMBG ke tindakan yang tercatat.**
Alat tindak lanjut rekomendasi gunung api untuk BPBD, pemerintah desa, dan pengelola pendakian.
Dikembangkan untuk MAGMA API Hackathon 2026 (PVMBG, Badan Geologi, Kementerian ESDM).

> **Sumber data: MAGMA Indonesia, PVMBG.** VULKARA bukan kanal peringatan resmi PVMBG. VULKARA tidak memprediksi,
> tidak menafsirkan, dan tidak mengubah status resmi. Tidak adanya perubahan status bukan berarti tidak ada bahaya.

Repositori: https://github.com/EkinIOT/VULKARA

---

## 1. Deskripsi singkat

Ketika rekomendasi sebuah gunung api di MAGMA berubah, VULKARA otomatis menandai semua jalur pendakian, desa, dan
titik kumpul yang terdaftar pada gunung itu sebagai **perlu ditinjau**. Petugas melihat perbandingan kata per kata
antara teks lama dan baru, memutuskan tindakan untuk tiap objek, dan setiap keputusan tercatat dalam **rekam jejak
yang tidak bisa diubah diam-diam**. Warga, pendaki, dan relawan membaca status dan teks rekomendasi asli PVMBG lewat
**halaman publik dan kode QR** yang bisa ditempel di pos pendakian atau balai desa.

## 2. Permasalahan

PVMBG mengamati dan merekomendasikan; pelaksanaannya ada pada pemerintah daerah dan pengelola kawasan. Di antara
keduanya ada tiga titik putus:

1. **Rekomendasi tidak otomatis menjadi keputusan.** Tidak ada tanda yang jelas bahwa sebuah jalur atau desa perlu
   ditinjau ulang ketika rekomendasi berubah (contoh: Marapi, Desember 2023, SOP pendakian tidak memuat larangan
   radius 3 km yang sudah direkomendasikan).
2. **Keputusan tidak terlacak.** Sulit mengetahui siapa sudah memutuskan apa, untuk versi rekomendasi yang mana,
   dan kapan.
3. **Warga membaca lewat perantara.** Informasi berpindah lewat rantai pesan sehingga isi dan waktunya kabur.

VULKARA tidak menggantikan peringatan resmi. VULKARA memperpendek dan memperjelas jeda antara rekomendasi PVMBG dan
tindakan di lapangan, dengan jejak yang bisa diaudit.

## 3. Pengguna

| Peran | Yang dilakukan |
|---|---|
| Petugas BPBD / pengelola pendakian | Meninjau objek yang ditandai, mencatat keputusan |
| Supervisor | Mendaftarkan objek, menandai keputusan untuk tampil publik, membaca rekam jejak |
| Publik (warga, pendaki, relawan) | Membaca status dan rekomendasi asli tanpa login, lewat halaman web atau QR |

## 4. Fitur utama dan cara kerja

```
MAGMA API ──(backend saja, token dipakai ulang, jeda ≥ 3 dtk)──▶ Penarik data (tiap 10 menit)
                                                                     │ hash isi; versi baru hanya bila berubah
                                                                     ▼
                     SQLite: gunung · versi_rekomendasi · objek · keputusan · audit_log (HMAC berantai)
                                                                     │
               ┌─────────────────────────────────────────────────────┴───────────────────────┐
               ▼                                                                             ▼
   Halaman petugas (login)                                                   Halaman publik (tanpa login)
   antrean tinjau · diff kata · keputusan · rekam jejak                      status + teks asli + QR
```

| # | Fitur | Cara kerja | Kode |
|---|---|---|---|
| 1 | **Penarik data MAGMA** | Mengambil tingkat aktivitas dan teks rekomendasi semua gunung api. Isi (level + teks) di-hash SHA-256; versi baru dibuat hanya bila isinya berubah, sehingga laporan harian yang isinya sama tidak memicu tinjauan ulang. Setiap data menyimpan waktu terbit dan waktu terakhir dicek; data yang tidak terkonfirmasi > 30 menit ditandai **kedaluwarsa** di layar. | `backend/app/magma/` |
| 2 | **Antrean tinjau otomatis** | Objek "perlu ditinjau" bila keputusan terakhirnya bukan untuk versi rekomendasi terbaru. Petugas melihat perbandingan kata per kata (kata dihapus/ditambah) tanpa penafsiran. | `backend/app/layanan.py`, `backend/app/diff.py` |
| 3 | **Keputusan per objek** | Tindakan: tidak ada perubahan, dibatasi, ditutup, perlu informasi tambahan, tidak terdampak. Catatan wajib. Keputusan terikat pada versi yang ditinjau; keputusan untuk versi lama ditolak. | `backend/app/routers/petugas.py` |
| 4 | **Rekam jejak** | Log append-only: tiap baris bertanda HMAC-SHA256 yang mengikat baris sebelumnya, sehingga pengubahan atau penghapusan satu baris terdeteksi. Basis data juga menolak UPDATE/DELETE lewat trigger. | `backend/app/audit.py`, `backend/app/db.py` |
| 5 | **Halaman publik + QR** | Tanpa login, ringan di HP. Status dan teks rekomendasi apa adanya, waktu terbit dan pembaruan. Keputusan hanya tampil bila supervisor menandainya, dengan label "Keputusan pengelola atau BPBD, bukan informasi PVMBG"; catatan internal tidak pernah tampil. | `backend/app/routers/publik.py`, `web/` |
| 6 | **Mode SIMULASI** | Gunung dan rekomendasi fiktif untuk latihan dan demo, dengan banner SIMULASI di setiap layar dan basis data terpisah dari data nyata. | `backend/app/magma/simulasi.py` |

## 5. Pemanfaatan API MAGMA

Mengacu pada dokumentasi resmi "MAGMA - OPEN API v2". Base URL: `https://vsi.esdm.go.id/data`.

| Endpoint | Dipakai untuk |
|---|---|
| `POST /api/login/stakeholder` | Token bearer dari App ID + Secret Key. Sekali, lalu disimpan di server (izin 0600) dan dipakai ulang |
| `GET /api/v2/volcano/list` | Tingkat aktivitas resmi tiap gunung (`ga_status`), nama, kabupaten, provinsi, tanggal berlaku |
| `GET /api/v2/volcano/var` | Teks rekomendasi dari laporan aktivitas (VAR) terakhir tiap gunung, beserta nomor dan tanggal laporan |

- Tingkat aktivitas diambil dari `volcano/list`; label ditampilkan sesuai label resmi ("Level II (Waspada)", dst.).
  Teks rekomendasi disalin apa adanya dari `volcano/var`, tanpa diringkas, diterjemahkan, atau diubah.
- Kepatuhan batas: login paling banyak 1x per jam (dicatat di basis data agar restart tidak melanggar; kegagalan
  jaringan tidak dihitung), jeda antarpermintaan ≥ 3 detik (`PollGuard`), 2 permintaan per 10 menit
  (±288/hari, batas resmi 60/menit dan 5.000/hari), cache wajib dengan waktu pembaruan.
- Semua panggilan dari backend. Kredensial hanya di variabel lingkungan server; logger HTTP dibisukan karena URL
  login memuat `secret_key`.

## 6. Teknologi

- **Backend:** Python 3.12+, FastAPI, Uvicorn, SQLAlchemy, SQLite (PostgreSQL lewat `DATABASE_URL`), Pydantic,
  argon2-cffi, segno (QR), httpx.
- **Frontend:** HTML, CSS, JavaScript biasa. Tanpa framework, build step, CDN, font, atau ikon dari luar.
- **Pengujian:** pytest (31 tes), pip-audit.

Daftar lengkap komponen beserta versi, sumber, dan lisensi: [docs/KOMPONEN.md](docs/KOMPONEN.md).
Semua komponen sumber terbuka.

## 7. Instalasi dan penggunaan

Butuh Python 3.12+ dan [uv](https://github.com/astral-sh/uv).

```bash
git clone https://github.com/EkinIOT/VULKARA.git
cd VULKARA/backend
uv venv .venv && uv pip install -p .venv/bin/python -r requirements-dev.txt
```

### Demo SIMULASI (tanpa kredensial)

```bash
./run-dev.sh
```

Buka http://127.0.0.1:8000. Akun demo dicetak di terminal. Masuk sebagai supervisor lalu tekan
**"Jalankan langkah simulasi berikutnya"** untuk mensimulasikan perubahan rekomendasi.

### Mode live (data MAGMA)

```bash
cp ../.env.example ../.env && chmod 600 ../.env    # isi MAGMA_APP_ID, MAGMA_SECRET_KEY, AUDIT_HMAC_KEY
VULKARA_ENV=prod VULKARA_MODE_DATA=live .venv/bin/python -m app.cli tarik           # uji sekali
VULKARA_ENV=prod VULKARA_MODE_DATA=live .venv/bin/python -m app.cli buat-pengguna \
    --nama "Nama" --no-hp 08xxxxxxxxxx --peran supervisor                              # akun petugas
VULKARA_ENV=prod VULKARA_MODE_DATA=live .venv/bin/uvicorn app.main:app_factory --factory --port 8000
```

`AUDIT_HMAC_KEY` dibuat dengan `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`. Akun dibuat lewat
terminal server; tidak ada fungsi admin di web. Hosting HTTPS dan langkah lain: [docs/PANDUAN-MANUSIA.md](docs/PANDUAN-MANUSIA.md).

### Alur penggunaan

1. Supervisor mendaftarkan jalur, desa, dan titik kumpul pada gunung yang menjadi wewenangnya (halaman **Objek**).
2. Saat rekomendasi berubah, objek muncul di **Antrean**. Petugas membuka **Tinjau**, membaca perbandingan teks,
   memilih tindakan, dan menulis catatan.
3. Supervisor menandai keputusan yang boleh tampil publik.
4. Publik membuka halaman gunung (atau memindai QR) dan membaca status, teks asli PVMBG, dan keputusan pengelola.
5. Supervisor memeriksa **Rekam jejak**; lencana menunjukkan apakah rantai HMAC utuh.

## 8. Keamanan

- Kredensial hanya di variabel lingkungan server; `.env`, token, dan basis data dikecualikan dari repositori
  (`.gitignore`). Contoh konfigurasi: [.env.example](.env.example).
- Login petugas dengan nomor HP + PIN (Argon2id), token sesi acak disimpan sebagai hash, cookie HttpOnly +
  SameSite=Strict (+Secure di HTTPS), sesi 12 jam.
- Pembatas 5 kegagalan per 15 menit per nomor HP dan per IP.
- Validasi ketat semua masukan (bidang tak dikenal ditolak), tidak ada fungsi unggah berkas, semua fungsi petugas
  butuh login, fungsi supervisor dibatasi peran.
- CSP ketat tanpa `unsafe-inline`, header keamanan, pemeriksaan Origin untuk permintaan yang mengubah data.
- Seluruh data dari sumber dirender sebagai teks (`textContent`), bukan HTML.

### Hasil pemindaian kerentanan dependensi

`pip-audit -r backend/requirements.lock.txt`, 12 Desember 2026:

```
No known vulnerabilities found
```

## 9. Akurasi dan atribusi

Setiap tampilan data bencana memuat sumber "MAGMA Indonesia, PVMBG", waktu terbit, waktu diperbarui, dan
pernyataan bahwa VULKARA bukan kanal peringatan resmi. Status ditampilkan sama dengan sumber (diuji otomatis). Data
cache yang kedaluwarsa diberi peringatan dan tidak disajikan sebagai kondisi terkini. Tidak memakai logo PVMBG,
Badan Geologi, atau Kementerian ESDM.

## 10. Struktur repositori

```
backend/
  app/            kode aplikasi (config, db, models, audit, security, magma/, routers/, cli)
  tests/          31 tes otomatis
  requirements*.txt, requirements.lock.txt
  run-dev.sh      menjalankan demo SIMULASI
web/              halaman statis (publik dan petugas)
docs/             KOMPONEN.md, PENJELASAN-KODE.md, PANDUAN-MANUSIA.md, API-KONTRAK.md
.env.example
```

## 11. Pengembangan lanjutan (roadmap)

Penyorot teks rekomendasi berbasis aturan (radius, sektor, nama sungai), metrik waktu respons, ekspor rekam jejak
(CSV), rantai kabar BPBD → desa → dusun dengan konfirmasi per dusun, dan mode latihan dengan skenario lebih
lengkap. Semuanya tetap tanpa menghitung status atau zona bahaya sendiri.

## 12. Penggunaan asisten AI

Asisten AI yang digunakan: **Claude (Anthropic)**, untuk perancangan arsitektur, penulisan kode backend dan
frontend, penulisan tes, peninjauan kesesuaian dengan aturan lomba, dan penyusunan dokumentasi. Seluruh keluaran
ditinjau tim; tim bertanggung jawab atas kebenaran, keamanan, dan lisensi kode. Penjelasan setiap berkas:
[docs/PENJELASAN-KODE.md](docs/PENJELASAN-KODE.md).

## 13. Hak dan lisensi

Hak ekonomi atas karya ini dialihkan kepada PVMBG - Badan Geologi - Kementerian ESDM sesuai Peraturan MAGMA API
Hackathon 2026. Komponen pihak ketiga tetap tunduk pada lisensinya masing-masing (lihat
[docs/KOMPONEN.md](docs/KOMPONEN.md)). Data MAGMA adalah milik PVMBG.
