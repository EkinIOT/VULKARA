# Kontrak API VULKARA (backend ↔ web)

Semua respons JSON. Waktu dalam ISO 8601 UTC (`2026-12-12T07:05:00Z`). Web menampilkannya dalam WIB
(`Intl.DateTimeFormat('id-ID', {timeZone: 'Asia/Jakarta', ...})`).

Galat: `{"detail": "pesan"}` dengan kode HTTP 400/401/403/404/409/422/429.

Permintaan yang mengubah data (POST) dari web harus dikirim dengan `credentials: 'same-origin'` dan
header `Content-Type: application/json`. Server memeriksa header `Origin`.

## Objek `meta` (ada di setiap respons yang memuat data bencana)

```json
{
  "sumber": "MAGMA Indonesia, PVMBG",
  "disclaimer": "VULKARA bukan kanal peringatan resmi PVMBG. Tidak adanya perubahan status bukan berarti tidak ada bahaya.",
  "mode_data": "live",            // "live" | "simulasi"
  "simulasi": false,              // true → tampilkan banner SIMULASI di layar
  "penarik_terakhir_sukses": "2026-12-12T07:00:00Z",  // null jika belum pernah
  "dihasilkan_pada": "2026-12-12T07:01:00Z"
}
```

Wajib ditampilkan di setiap tampilan data bencana (lihat `renderAtribusi` di `web/js/common.js`):
`Sumber: MAGMA Indonesia, PVMBG. Dipublikasikan: [published_at]. Diperbarui: [diperbarui_at]. VULKARA bukan kanal
peringatan resmi PVMBG. Tidak adanya perubahan status bukan berarti tidak ada bahaya.`

Jika `kedaluwarsa: true`: tampilkan peringatan mencolok
`Data terakhir diperbarui pada [diperbarui_at], mungkin bukan yang terbaru.` dan JANGAN beri kesan data terkini.

## Publik (tanpa login)

### `GET /api/publik/gunung`
```json
{
  "meta": {...},
  "items": [
    {
      "kode": "SIM-A", "nama": "Gunung Contoh A (SIMULASI)", "wilayah": "Jawa Barat",
      "level": 2, "level_label": "Level II (Waspada)",
      "published_at": "...", "diperbarui_at": "...", "kedaluwarsa": false
    }
  ]
}
```
`level` bisa `null` bila sumber tidak memberi angka. `level_label` selalu teks dari sumber, tampilkan apa adanya.

### `GET /api/publik/gunung/{kode}`
```json
{
  "meta": {...},
  "gunung": {"kode": "...", "nama": "...", "wilayah": "..."},
  "versi": {
    "nomor": 3, "level": 2, "level_label": "Level II (Waspada)",
    "teks_rekomendasi": "teks asli PVMBG, apa adanya, boleh multi-baris",
    "published_at": "...", "diambil_at": "...", "diperbarui_at": "...", "kedaluwarsa": false
  },
  "keputusan_publik": [
    {"objek_nama": "Jalur Pendakian Utara", "objek_jenis": "jalur", "objek_jenis_label": "Jalur pendakian",
     "tindakan": "ditutup", "tindakan_label": "Ditutup", "diputuskan_at": "...", "versi_nomor": 3}
  ],
  "label_keputusan": "Keputusan pengelola atau BPBD, bukan informasi PVMBG",
  "qr_url": "/api/publik/gunung/SIM-A/qr.svg"
}
```
`versi` bisa `null` bila belum ada data. Teks rekomendasi ditampilkan dengan `textContent` (jangan innerHTML),
`white-space: pre-wrap`. Keputusan publik tampil di blok terpisah dengan `label_keputusan` sebagai judul.

### `GET /api/publik/gunung/{kode}/qr.svg`
Gambar SVG kode QR yang mengarah ke halaman publik gunung itu.

## Autentikasi

### `POST /api/auth/masuk`  body `{"no_hp": "081234567890", "pin": "123456"}`
200 → `{"pengguna": {...}}` dan cookie sesi HttpOnly. 401 jika salah. 429 jika terlalu banyak percobaan
(5 kegagalan per 15 menit per nomor HP dan per IP).

### `POST /api/auth/keluar`  → `{"ok": true}`

### `GET /api/auth/saya`  → 200 `{"pengguna": {"id": 1, "nama": "...", "peran": "petugas"|"supervisor", "gunung_kode": ["SIM-A"] | null}}` atau 401

## Petugas (login wajib; 401 jika belum masuk → arahkan ke `masuk.html`)

### `GET /api/petugas/antrean`
Objek yang perlu ditinjau (keputusan terakhirnya bukan untuk versi terbaru gunungnya, atau belum pernah diputuskan).
```json
{
  "meta": {...},
  "jumlah_perlu_ditinjau": 4,
  "items": [
    {
      "objek": {"id": 7, "nama": "Desa Sukamaju", "jenis": "desa", "jenis_label": "Desa"},
      "gunung": {"kode": "SIM-A", "nama": "..."},
      "versi_terbaru": {"id": 12, "nomor": 3, "level": 3, "level_label": "...", "published_at": "...", "diambil_at": "..."},
      "keputusan_terakhir": null | {"tindakan": "...", "tindakan_label": "...", "versi_nomor": 2, "diputuskan_at": "...", "oleh": "Nama"},
      "menunggu_sejak": "2026-12-12T07:05:00Z"
    }
  ]
}
```
Urutkan dari yang menunggu paling lama. Tampilkan sebagai masalah (warna peringatan), bukan daftar biasa.

### `GET /api/petugas/objek`  (opsional `?gunung=KODE`)
```json
{"items": [{"id": 7, "nama": "...", "jenis": "desa", "jenis_label": "Desa", "keterangan": "...",
            "gunung": {"kode": "...", "nama": "..."}, "perlu_ditinjau": true,
            "keputusan_terakhir": null | {"id": 31, "tindakan": "...", "tindakan_label": "...", "versi_nomor": 3,
                                          "diputuskan_at": "...", "oleh": "...", "tampil_publik": false}}]}
```

### `GET /api/petugas/objek/{id}`
```json
{
  "meta": {...},
  "objek": {...seperti di atas...},
  "versi_terbaru": {"id": 12, "nomor": 3, "level": 3, "level_label": "...", "teks_rekomendasi": "...",
                    "published_at": "...", "diambil_at": "...", "diperbarui_at": "...", "kedaluwarsa": false},
  "versi_pembanding": null | {"id": 10, "nomor": 2, "level": 2, "level_label": "...", "teks_rekomendasi": "...", "published_at": "..."},
  "diff": [{"op": "sama"|"hapus"|"tambah", "teks": "..."}],
  "riwayat_keputusan": [{"id": 31, "tindakan": "...", "tindakan_label": "...", "catatan": "...", "versi_nomor": 2,
                          "diputuskan_at": "...", "oleh": "...", "tampil_publik": false}],
  "pilihan_tindakan": [{"kode": "tidak_ada_perubahan", "label": "Tidak ada perubahan"}, ...]
}
```
`versi_pembanding` = versi yang terakhir diputuskan untuk objek ini, atau versi sebelum versi terbaru bila objek belum
pernah diputuskan. `diff` adalah perbandingan kata per kata dari pembanding ke terbaru. Render: `hapus` dengan `<del>`,
`tambah` dengan `<ins>`, semua via `textContent`.

### `POST /api/petugas/objek/{id}/keputusan`  body `{"versi_id": 12, "tindakan": "ditutup", "catatan": "min 3 karakter"}`
201 → `{"keputusan": {...}}`. 409 jika `versi_id` bukan versi terbaru (ada versi lebih baru: muat ulang halaman).
403 jika gunung di luar wewenang pengguna.

Kode tindakan: `tidak_ada_perubahan`, `dibatasi`, `ditutup`, `perlu_info`, `tidak_terdampak`.

### `POST /api/petugas/objek`  (supervisor) body `{"gunung_kode": "SIM-A", "jenis": "jalur"|"desa"|"titik_kumpul"|"jembatan"|"lokasi_kerja", "nama": "...", "keterangan": "...", "sungai": "", "lat": null, "lon": null}`

### `POST /api/petugas/objek/{id}/lokasi`  (supervisor) body `{"sungai": "Kali Watu", "lat": -7.29, "lon": 110.29}` → `{"objek": {...}}`
Lintang −11,5…6,5 dan bujur 94,5…141,5 (rentang Geohazard Location Awareness); keduanya diisi atau keduanya `null`.
201 → `{"objek": {...}}`

### `POST /api/petugas/keputusan/{id}/publik`  (supervisor) body `{"tampil_publik": true}` → `{"keputusan": {...}}`

### `GET /api/petugas/gunung` → `{"meta": {...}, "items": [{"kode", "nama", "wilayah", "level", "level_label", "published_at", "diperbarui_at", "kedaluwarsa", "jumlah_objek", "jumlah_perlu_ditinjau"}]}`

### `GET /api/petugas/audit?limit=100`  (supervisor)
```json
{"verifikasi": {"utuh": true, "jumlah_baris": 57, "baris_rusak": null},
 "items": [{"id": 57, "waktu": "...", "aktor": "Nama"|"sistem", "aksi": "keputusan_dibuat", "entitas": "keputusan",
            "entitas_id": 31, "data": {...}, "hmac": "ab12...", "hmac_sebelumnya": "..."}]}
```

### `GET /api/petugas/penarik` → status penarik data
```json
{"mode_data": "simulasi", "interval_detik": 600, "terakhir_sukses": "...", "terakhir_galat": null | {"waktu": "...", "pesan": "..."},
 "langkah_simulasi": 1, "jumlah_langkah_simulasi": 4}
```

### `POST /api/petugas/simulasi/langkah`  (supervisor, hanya mode simulasi) → menjalankan langkah skenario berikutnya dan
penarikan data segera. → `{"langkah_simulasi": 2, "versi_baru": 1}`


## Jendela lahar (login wajib)

Semua kutipan (`kutipan`, `klimatologi`, `getaran_banjir`, `deskripsi_visual`, `remark`, slot `tp`) adalah teks/nilai
sumber apa adanya. Setiap blok membawa `sumber`; data simulasi berlabel `DATA CONTOH`.

### `GET /api/petugas/lahar`
`{"meta": {..., "catatan_lahar", "sumber_hujan": "nonaktif"|"bmkg"|"contoh", "lahar_galat"}, "jumlah_jendela_aktif", "jumlah_perlu_ditinjau", "items": [{"kode", "nama", "level", "level_label", "jendela": {...}|null, "jumlah_objek_alur_sungai", "jumlah_objek_lain", "jumlah_perlu_ditinjau", "laporan_terakhir": {...}, "pengaturan": {...}|null, "prakiraan": {"sumber", "slot_melewati_ambang", "tp_tertinggi"}|null}]}`
Hanya gunung dalam wewenang pengguna yang punya objek di alur sungai atau jendela aktif.

### `GET /api/petugas/lahar/{kode}`
`{"meta", "gunung", "versi", "kalimat_lahar": ["baris rekomendasi yang menyebut lahar"], "laporan_terakhir": {"periode", "periode_akhir", "klimatologi", "getaran_banjir": [...], "url_magma", "sumber"}, "riwayat_getaran_banjir": [...], "letusan_terbaru": [...], "prakiraan": {"sumber", "lokasi", "slot": [{"waktu_lokal", "waktu_utc", "tp", "cuaca", "melewati_ambang"}], "ambang_mm_3jam", "sumber_ambang"}|null, "pengaturan", "jendela": {"id", "nomor", "aktif", "dibuka_at", "berakhir_at", "pemicu": [...]}|null, "riwayat_jendela", "objek": [{"id", "nama", "jenis", "sungai", "lat", "lon", "alasan": [{"jenis", "teks", "kutipan"?, "sumber"?}], "lokasi", "keputusan", "perlu_ditinjau"}], "jumlah_objek_lain", "pilihan_tindakan"}`

### `POST /api/petugas/lahar/{kode}/keputusan` body `{"objek_id": 5, "jendela_id": 2, "tindakan": "ditutup", "catatan": "min 3 karakter"}`
201 `{"keputusan": {...}}`; 409 bila tidak ada jendela aktif, `jendela_id` bukan jendela aktif, atau objek tidak ditandai.

### `POST /api/petugas/lahar/{kode}/jendela/buka` (supervisor) body `{"catatan": "alasan"}` → 201 `{"jendela": {...}}`
### `POST /api/petugas/lahar/{kode}/jendela/tutup` (supervisor) body `{"catatan": "alasan"}` → `{"jendela": {...}}`; 409 bila tidak ada jendela aktif
### `POST /api/petugas/lahar/{kode}/pengaturan` (supervisor) body `{"adm4_hulu": "35.08.01.2001", "ambang_mm_3jam": 20, "sumber_ambang": "wajib bila ambang diisi", "durasi_jam": 24}` → `{"pengaturan", "peringatan"}`

### Tambahan pada `GET /api/publik/gunung/{kode}`
`"laporan_terakhir": {"periode", "periode_akhir", "url_magma", "getaran_banjir": [...], "sumber"}|null`. Tidak memuat jendela, keputusan lahar, atau catatan internal.
