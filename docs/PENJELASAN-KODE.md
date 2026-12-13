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
| `magma/live.py` | (Diperbarui 13 Des) Waktu terbit dari kalimat periode resmi (`periode_laporan`), karena pada laporan 6 jam `noticenumber` = jam awal periode. Tambahan `ambil_letusan` (VEN) dan `cek_lokasi` (my-location, tanpa token, tetap lewat PollGuard). Jawaban 429 menyimpan Retry-After dan permintaan berikutnya ditahan sampai lewat. Klien MAGMA: login App ID + Secret Key, token disimpan berkas 0600 dan dipakai ulang, retry 401 hanya bila batas login mengizinkan. Dua endpoint resmi: `volcano/list` (tingkat resmi) + `volcano/var` (teks rekomendasi), digabung per kode gunung di `gabungkan`. Logger httpx dibisukan karena URL login memuat secret_key. | "Kenapa tingkat dari daftar, bukan VAR?" → VAR bisa terbit sebelum perubahan tingkat. "Kenapa laporan harian tidak membuat versi baru?" → hash hanya atas level dan teks, bukan tanggal. |
| `magma/pollguard.py` | Satu tempat penegak batas: jeda ≥ 3 dtk antarpermintaan; login ≤ 1x/jam dicatat di DB (aman terhadap restart). | |
| `magma/ingest.py` | `hash_isi` (SHA-256 atas level, label, teks, waktu terbit), `simpan` (versi baru hanya bila hash berubah; bila sama hanya memperbarui `dicek_at`), `tarik_sekali` (galat dicatat, tidak menghentikan penjadwal), `Penjadwal` (loop asyncio). | "Bagaimana cache kedaluwarsa?" → `dicek_at` lebih tua dari `STALE_AFTER_SECONDS` → `kedaluwarsa: true` → layar memberi peringatan. |
| `magma/simulasi.py` | Gunung fiktif SIM-A/SIM-B dan 4 langkah skenario buatan tim, termasuk bagian laporan fiktif (klimatologi, kegempaan dengan *Getaran Banjir* di langkah 3), kejadian letusan fiktif, dan tiruan cek lokasi. | Bukan data MAGMA, berlabel SIMULASI/DATA CONTOH di setiap layar. |
| `lahar.py` | **Jendela lahar.** Menyimpan laporan VAR (`laporan_var`), kejadian letusan (`kejadian_letusan`), hasil cek lokasi objek (`cek_lokasi`), prakiraan hujan (`prakiraan_hujan`), pengaturan BPBD (`pengaturan_lahar`), jendela (`jendela_lahar`), dan keputusan per jendela (`keputusan_lahar`). `evaluasi` membuka/memperpanjang jendela dari pemicu baru (Getaran Banjir pada laporan VAR baru; slot prakiraan ≥ ambang BPBD) dan menutup jendela yang lewat durasinya. Pemicu yang sama tidak dipakai dua kali. `objek_relevan` menandai objek dengan alasan yang bisa ditelusuri: jenis objek, nama sungai, kutipan rekomendasi yang menyebut sungai itu, KRB/overlay dari MAGMA. `putaran` dipanggil penarik setelah status tersimpan; setiap langkah berdiri sendiri sehingga kegagalan lahar tidak pernah menggagalkan penarikan status. | "Apakah ini prediksi lahar?" → Tidak. Pemicu otomatis resmi hanya kalimat *Getaran Banjir* dari PVMBG; prakiraan hujan berasal dari BMKG dan ambangnya ditetapkan BPBD dengan sumber wajib. "Kenapa tidak bilang aman saat jendela tutup?" → tidak adanya pemicu bukan bukti tidak ada bahaya; layar menyatakannya. "Kenapa teks dicocokkan, bukan NLP?" → agar kutipan selalu potongan teks asli yang bisa dicek. |
| `routers/lahar.py` | `GET /api/petugas/lahar` (ringkasan), `GET /api/petugas/lahar/{kode}` (detail), keputusan per objek per jendela (409 bila jendela sudah berganti atau objek tidak ditandai), buka/tutup manual dan pengaturan (supervisor). | "Siapa yang menetapkan ambang?" → supervisor BPBD, tercatat di rekam jejak beserta sumbernya. |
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
- `test_lahar.py`: periode laporan 6 jam vs 24 jam, kutipan rekomendasi utuh, alur jendela lengkap di simulasi
  (pemicu Getaran Banjir dan DATA CONTOH hujan, keputusan, pemicu sama tidak membuka jendela kedua, jendela
  berakhir dengan alasan "bukan pernyataan aman"), hak supervisor, validasi koordinat dan ambang, publik tanpa data
  internal, parser BMKG (termasuk redirect), VEN dan cek lokasi tanpa token, Retry-After, migrasi kolom objek.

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
6. **Apa beda Jendela lahar dengan antrean biasa?** Antrean biasa bergerak saat teks rekomendasi berubah. Lahar
   sering terjadi saat teks tidak berubah (misalnya Semeru: rekomendasi sama berbulan-bulan, Getaran Banjir tercatat
   berkali-kali). Jendela lahar membuat objek di alur sungai ditinjau pada saat itu juga.
7. **Data apa yang tidak resmi?** Prakiraan hujan BMKG (berlabel "Sumber: BMKG", nonaktif bawaan) dan seluruh data
   mode simulasi (berlabel SIMULASI/DATA CONTOH). Ambang hujan adalah keputusan BPBD, bukan data.
