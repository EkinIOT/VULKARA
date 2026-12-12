# Penjelasan kode VULKARA

Untuk persiapan presentasi finalis: setiap anggota harus bisa menjelaskan bagian mana pun (Ketentuan Teknis Bab 9).

## Alur satu kalimat

Penjadwal memanggil klien MAGMA → `ingest.simpan` menghitung hash isi tiap gunung dan membuat versi baru bila
berubah → semua objek di gunung itu otomatis "perlu ditinjau" karena keputusan terakhirnya bukan untuk versi
terbaru → petugas melihat diff dan mencatat keputusan yang terikat pada versi itu → setiap perubahan ditulis ke
`audit_log` berantai HMAC → halaman publik membaca versi terbaru + keputusan yang ditandai supervisor.

## Berkas backend (`backend/app/`)

| Berkas | Isi | Hal yang mungkin ditanya juri |
|---|---|---|
| `config.py` | Membaca `.env`/lingkungan. Menolak start bila mode live tanpa kredensial, atau mode simulasi di luar dev tanpa `VULKARA_IZINKAN_SIMULASI=true`. Polling minimum 3 dtk. Basis data simulasi berkas terpisah. | "Di mana Secret Key disimpan?" → hanya variabel lingkungan server. |
| `db.py` | Mesin SQLAlchemy, waktu UTC, trigger yang menolak UPDATE/DELETE pada `audit_log` (SQLite dan PostgreSQL). | "Bagaimana log tidak bisa diubah?" → trigger + rantai HMAC. |
| `models.py` | Tabel: gunung, versi_rekomendasi, objek, pengguna, keputusan, sesi, percobaan_masuk, audit_log, app_state. | Status "perlu ditinjau" tidak disimpan; dihitung. |
| `magma/client.py` | Bentuk data seragam `DataGunung` untuk klien live dan simulasi. | |
| `magma/live.py` | Klien MAGMA: login App ID + Secret Key, token disimpan berkas 0600 dan dipakai ulang, retry 401 hanya bila batas login mengizinkan. Dua endpoint resmi: `volcano/list` (tingkat resmi) + `volcano/var` (teks rekomendasi), digabung per kode gunung di `gabungkan`. Logger httpx dibisukan karena URL login memuat secret_key. | "Kenapa tingkat dari daftar, bukan VAR?" → VAR bisa terbit sebelum perubahan tingkat. "Kenapa laporan harian tidak membuat versi baru?" → hash hanya atas level dan teks, bukan tanggal. |
| `magma/pollguard.py` | Satu tempat penegak batas: jeda ≥ 3 dtk antarpermintaan; login ≤ 1x/jam dicatat di DB (aman terhadap restart). | |
| `magma/ingest.py` | `hash_isi` (SHA-256 atas level, label, teks, waktu terbit), `simpan` (versi baru hanya bila hash berubah; bila sama hanya memperbarui `dicek_at`), `tarik_sekali` (galat dicatat, tidak menghentikan penjadwal), `Penjadwal` (loop asyncio). | "Bagaimana cache kedaluwarsa?" → `dicek_at` lebih tua dari `STALE_AFTER_SECONDS` → `kedaluwarsa: true` → layar memberi peringatan. |
| `magma/simulasi.py` | Gunung fiktif SIM-A/SIM-B dan 4 langkah skenario buatan tim. | Bukan data MAGMA, berlabel SIMULASI di setiap layar. |
| `diff.py` | Diff kata per kata dengan `difflib`; spasi dan baris baru dipertahankan sehingga teks asli dapat direkonstruksi persis. | "Apakah sistem menafsirkan?" → tidak, hanya menandai tambah/hapus. |
| `layanan.py` | Logika antrean: objek perlu ditinjau bila keputusan terakhirnya bukan untuk versi terbaru. Versi pembanding = versi yang terakhir diputuskan untuk objek itu. Teks sumber, disclaimer, label keputusan. | |
| `audit.py` | `catat`: HMAC-SHA256(kunci, isi baris + HMAC sebelumnya). `verifikasi_rantai`: hitung ulang dari baris pertama. Kunci HMAC hanya di server. | "Bagaimana mendeteksi pemalsuan?" → ubah satu baris → HMAC tak cocok; hapus/sisip → rantai terputus. |
| `security.py` | Argon2id untuk PIN, token sesi acak 256 bit disimpan sebagai SHA-256, cookie HttpOnly+SameSite=Strict(+Secure di HTTPS), 5 gagal/15 menit per HP dan per IP, CSP ketat, cek Origin untuk POST. | |
| `schemas.py` | Pydantic `extra='forbid'`: bidang tak dikenal ditolak, panjang dan pola dibatasi. | |
| `routers/publik.py` | Tanpa login, baca-saja. Hanya keputusan terakhir per objek yang ditandai publik, tanpa catatan. QR SVG via segno. | |
| `routers/auth.py` | Masuk/keluar/saya. Waktu respons serupa untuk nomor tak dikenal (hash tiruan). | |
| `routers/petugas.py` | Antrean, detail+diff, keputusan (409 bila versi bukan terbaru), daftar objek, pendaftaran objek (supervisor), publikasi keputusan (supervisor), rekam jejak (supervisor), status penarik, langkah simulasi. | "Bisakah petugas memutuskan untuk versi lama?" → tidak, 409. |
| `cli.py` | Buat/nonaktifkan pengguna, tarik sekali, seed demo simulasi, verifikasi audit. Tidak ada fungsi admin di web. | |
| `main.py` | Merakit aplikasi: middleware, router, penjadwal, berkas statis `web/`. Dokumentasi OpenAPI hanya di dev. | |

## Sisi klien (`web/`)

HTML/CSS/JS biasa tanpa pustaka. `js/common.js` berisi pembungkus `fetch`, format waktu WIB, `renderAtribusi`
(satu komponen untuk sumber + waktu + disclaimer di semua layar), banner SIMULASI, dan lencana level. Semua data
dirender via `textContent` (tanpa `innerHTML`), sehingga teks dari sumber tidak bisa menyisipkan skrip. CSP melarang
skrip/gaya inline.

## Tes (`backend/tests/`)

- `test_alur_inti.py`: alur demo penuh, atribusi publik, status publik identik dengan sumber, versi tidak berubah
  bila isi sama, data kedaluwarsa ditandai, QR.
- `test_keamanan.py`: butuh login, peran, pembatas percobaan, bidang tak dikenal, Origin asing, header, hash PIN
  dan sesi, trigger audit, deteksi pemalsuan, PollGuard, batas login 1x/jam, aturan mode simulasi/live.
- `test_diff.py`: diff merekonstruksi teks asli.

## Pertanyaan juri yang mungkin muncul

1. **Apa yang terjadi bila MAGMA tidak bisa diakses?** Penarik mencatat galat (tampil di dashboard), data lama
   tetap tampil tapi diberi tanda kedaluwarsa setelah `STALE_AFTER_SECONDS`.
2. **Apakah VULKARA mengubah status?** Tidak. `level_label` dan teks rekomendasi disalin apa adanya; tes
   membandingkannya dengan sumber.
3. **Mengapa tidak kirim SMS/WA otomatis ke warga?** Bukan kanal resmi, butuh data pribadi, dan pesan salah berisiko.
4. **Bagaimana skala ke seluruh Indonesia?** Satu proses + SQLite cukup untuk satu kabupaten; PostgreSQL lewat
   `DATABASE_URL` untuk lebih besar. Objek dikonfigurasi per gunung tanpa mengubah kode.
5. **Kenapa kunci HMAC, bukan hash biasa?** Dengan hash biasa, penyerang yang bisa menulis DB bisa menghitung ulang
   seluruh rantai. Dengan HMAC, ia juga butuh kunci yang hanya ada di variabel lingkungan server.
