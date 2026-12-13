# Panduan langkah yang harus dikerjakan manusia

Bagian ini tidak bisa (dan tidak boleh) dikerjakan oleh asisten AI: kredensial, dokumentasi API resmi, hosting,
pernyataan hak, dan pengumpulan. Kerjakan berurutan.

---

## 1. Siapkan kredensial MAGMA dengan aman (±10 menit)

Panitia memberi tim **satu pasang** App ID + Secret Key. Aturan: kredensial hanya di server, tidak pernah di kode,
repositori, chat, atau screenshot (Ketentuan Teknis 2.4–2.6). Bocor dua kali = pelanggaran.

1. Di folder `VULKARA/`, salin contoh konfigurasi:
   ```bash
   cp .env.example .env
   chmod 600 .env
   ```
2. Buka `.env` di editor dan isi **hanya di komputer/server Anda**:
   ```
   MAGMA_BASE_URL=<alamat dasar API dari dokumentasi panitia>
   MAGMA_APP_ID=<App ID tim>
   MAGMA_SECRET_KEY=<Secret Key tim>
   ```
3. Buat kunci HMAC rekam jejak dan tempel ke `AUDIT_HMAC_KEY=`:
   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
4. Pastikan `.env` tidak ikut git: `git check-ignore .env` harus mencetak `.env`.
5. **Jangan** menempelkan Secret Key ke chat dengan asisten AI. Yang boleh dibagikan ke asisten hanya isi
   dokumentasi API (alamat endpoint, contoh respons dengan nilai token dihapus).

## 2. Klien MAGMA live (sudah diisi dari dokumentasi resmi)

Sumber: "MAGMA - OPEN API v2" (documenter.getpostman.com/view/8106830/2sBY4Mu1rW). Yang dipakai:

| Endpoint | Untuk |
|---|---|
| `POST /api/login/stakeholder?app_id=…&secret_key=…` | Token bearer, sekali, disimpan di `backend/data/.magma_token` (0600) |
| `GET /api/v2/volcano/list` | Tingkat aktivitas resmi (`ga_status`), wilayah, tanggal berlaku |
| `GET /api/v2/volcano/var` | Teks rekomendasi dari laporan aktivitas terakhir tiap gunung |

Dua permintaan per putaran, tiap 10 menit (±288/hari; batas resmi 60/menit dan 5.000/hari).

Uji sekali. **Login hanya 1x per jam**, dan sistem menahannya sendiri. Bila login berhasil tetapi pengambilan data
gagal, token sudah tersimpan, jadi perintah yang sama boleh diulang tanpa login baru:

```bash
cd backend
VULKARA_ENV=prod VULKARA_MODE_DATA=live .venv/bin/python -m app.cli tarik
```

Berhasil: `OK: N gunung diterima, versi baru: N`. Lalu jalankan servernya dalam mode live:

```bash
VULKARA_ENV=prod VULKARA_MODE_DATA=live .venv/bin/uvicorn app.main:app_factory --factory --port 8000
```

## 3. Buat akun petugas nyata (mode live)

Tidak ada fungsi admin di web (aturan: tidak boleh ada fungsi admin tanpa autentikasi; kami memilih tidak ada sama
sekali). Akun dibuat di terminal server:

```bash
cd backend
.venv/bin/python -m app.cli buat-pengguna --nama "Nama Supervisor" --no-hp 08xxxxxxxxxx --peran supervisor
```

PIN diminta secara tersembunyi (6–12 digit). Tambahkan `--gunung KODE1,KODE2` untuk membatasi wewenang.
Lalu daftarkan objek (jalur, desa, titik kumpul) lewat halaman **Objek** setelah masuk sebagai supervisor.

## 4. Jalankan untuk demo lokal (mode SIMULASI)

```bash
cd backend
uv venv .venv && uv pip install -p .venv/bin/python -r requirements-dev.txt
VULKARA_ENV=dev VULKARA_MODE_DATA=simulasi .venv/bin/python -m app.cli seed-demo
VULKARA_ENV=dev VULKARA_MODE_DATA=simulasi .venv/bin/uvicorn app.main:app_factory --factory --port 8000
```

Buka http://127.0.0.1:8000. Akun demo dicetak oleh `seed-demo` (lihat juga `DEMO_PENGGUNA` di
`backend/app/cli.py`). Akun demo hanya ada di basis data simulasi (berkas terpisah).

## 5. Hosting HTTPS untuk demo daring (wajib bila didemokan daring)

Pilihan paling sederhana yang tetap sumber terbuka: satu VPS Linux + **Caddy** (Apache-2.0, HTTPS otomatis dari
Let's Encrypt).

1. Sewa VPS kecil (1 vCPU, 1 GB RAM cukup), arahkan domain/subdomain ke IP-nya (record A).
2. Di VPS: pasang Python 3.12+ dan `uv`, salin repositori (tanpa `.env`), buat `.env` langsung di server.
3. Isi `.env` server: `VULKARA_ENV=prod`, `PUBLIC_BASE_URL=https://domain-anda`, kredensial MAGMA, `AUDIT_HMAC_KEY`.
4. Jalankan aplikasi hanya di localhost:
   ```bash
   .venv/bin/uvicorn app.main:app_factory --factory --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips=127.0.0.1
   ```
   (gunakan systemd agar hidup terus).
5. Caddyfile:
   ```
   domain-anda {
       reverse_proxy 127.0.0.1:8000
   }
   ```
6. Tanyakan panitia dulu apakah halaman publik boleh di-host (pertanyaan no. 5 di dokumen).

Untuk demo SIMULASI di server, set `VULKARA_MODE_DATA=simulasi` **dan** `VULKARA_IZINKAN_SIMULASI=true`.
Banner SIMULASI otomatis tampil. Data yang dikumpulkan/dinilai harus mode live.

### 5a. Render (yang dipakai tim, `render.yaml`)

- **Demo SIMULASI** (`vulkara-demo`): `start-demo.sh` membuat data contoh lalu menjalankan server. Disk Render free
  bersifat sementara, jadi data demo kembali ke awal setiap layanan tidur/mulai ulang (wajar untuk demo).
- Kedua skrip menjalankan uvicorn dengan `--proxy-headers --forwarded-allow-ips=*`. Tanpa ini, semua pengunjung
  tampak ber-IP proxy Render, sehingga 5 PIN salah dari satu orang mengunci masuk untuk **semua** juri selama
  15 menit (sudah diuji: sebelum perbaikan 429, sesudah 200).
- Build memakai `requirements.lock.txt` agar versi yang terpasang sama dengan hasil pip-audit dan `docs/KOMPONEN.md`.
- **Data MAGMA asli** (`vulkara-live`, opsional): hapus tanda `#` pada blok kedua di `render.yaml`, atau buat Web
  Service manual dengan root `backend`, build `pip install -r requirements.lock.txt`, start `bash start-live.sh`.
  Isi di dashboard Render (Environment, bukan di repo): `VULKARA_ENV=prod`, `VULKARA_MODE_DATA=live`,
  `MAGMA_APP_ID`, `MAGMA_SECRET_KEY`, `AUDIT_HMAC_KEY` (acak ≥ 32 karakter).
- **`MAGMA_TOKEN` (disarankan untuk Render free):** layanan free tidur setelah 15 menit tanpa pengunjung, dan disk
  sementara menghapus berkas token. Tanpa `MAGMA_TOKEN`, setiap bangun harus login, padahal login dibatasi 1x/jam:
  bangun kedua dalam satu jam gagal login dan halaman kosong. Ambil token sekali dari server/laptop tim yang sudah
  login (`backend/data/.magma_token`), lalu tempel ke `MAGMA_TOKEN` di dashboard Render. Ingat: login dari siapa pun
  (laptop, server lain, Postman) memakai jatah 1x/jam yang sama untuk satu App ID.
- Kredensial dinonaktifkan panitia 14 Des 07.00 WIB (kecuali finalis). Setelah itu data live berhenti diperbarui
  dan layar menampilkan peringatan kedaluwarsa; itu perilaku yang benar.

## 6. Sebelum pengumuman/pengumpulan (Minggu 13 Des)

- [ ] `cd backend && .venv/bin/python -m pytest -q` lulus.
- [ ] `.venv/bin/pip-audit -r requirements.lock.txt` lalu tempel hasilnya ke dokumentasi.
- [ ] Pindai rahasia sebelum push: `git log -p | grep -iE "secret|token|app_id"` tidak memuat nilai asli.
- [ ] Cek setiap layar data bencana memuat sumber, waktu terbit, waktu diperbarui, dan disclaimer.
- [ ] Bandingkan status di VULKARA dengan magma.esdm.go.id untuk beberapa gunung (panitia akan melakukannya).
- [ ] Isi `docs/KOMPONEN.md` (nama, versi, sumber, lisensi) dari `backend/requirements.lock.txt`.
- [ ] Pernyataan pengalihan hak ekonomi ditandatangani semua anggota.
- [ ] Pernyataan penggunaan AI (Claude) dan kegunaannya di dokumentasi.
- [ ] Rekam video demo (alur: rekomendasi berubah → antrean → keputusan → rekam jejak → halaman publik + QR).
- [ ] Kumpulkan sebelum 14 Desember 2026.

## 6a. Jendela lahar (±10 menit)

1. Di halaman **Objek**, untuk tiap jembatan, lokasi kerja (mis. tambang pasir), dan desa di bantaran sungai: pilih
   jenis yang sesuai, isi **nama sungai persis seperti tertulis di rekomendasi PVMBG** (mis. "Besuk Kobokan"), dan
   isi koordinat bila ada. KRB di titik itu dibaca dari MAGMA pada putaran penarikan berikutnya (≤ 3 objek per putaran).
2. (Opsional) Prakiraan hujan BMKG: isi `LAHAR_HUJAN_SUMBER=bmkg` di `.env`, lalu di halaman **Jendela lahar** isi
   kode desa adm4 di hulu, ambang mm per 3 jam, dan **sumber ambang** (SOP/kajian BPBD). Tanpa ambang, prakiraan
   hanya ditampilkan dan tidak membuka jendela. Tanyakan ke panitia bila ragu soal sumber data di luar MAGMA.
3. Uji: `.venv/bin/python -m app.cli tarik` mencetak ringkasan JendelaLahar (laporan baru, letusan, cek lokasi,
   prakiraan, pemicu).

## 7. Jika kredensial bocor

Segera lapor ke panitia lewat kanal resmi (bukan grup peserta), hentikan server, hapus `backend/data/.magma_token`,
ganti kredensial di `.env` dengan pengganti dari panitia.
