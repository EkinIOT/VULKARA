# VULKARA

Alat tindak lanjut rekomendasi PVMBG untuk BPBD, desa, dan pengelola pendakian. Dibuat untuk MAGMA API Hackathon 2026.

Ketika rekomendasi di MAGMA berubah, VULKARA menandai jalur dan desa yang perlu ditinjau, petugas memutuskan, dan sistem mencatat siapa yang sudah dan belum bertindak. VULKARA tidak memprediksi, tidak mengubah status resmi, dan bukan kanal peringatan resmi PVMBG.

**Status:** kerangka tampilan dengan data contoh. Belum terhubung ke API MAGMA dan belum ada backend.

## Struktur

```
web/
  index.html             halaman publik (status dan rekomendasi apa adanya)
  masuk.html             formulir masuk petugas (kerangka)
  petugas/
    index.html           antrean tinjau dan keputusan per objek
    rantai-kabar.html    status konfirmasi BPBD, kecamatan, desa, dusun
    rekam-jejak.html     catatan keputusan
  css/                   tokens.css (palet), base.css, components.css
  js/                    ui.js, layout.js, data-contoh.js, page-*.js
  assets/                logo.svg, favicon.svg
.env.example             daftar variabel lingkungan (tanpa nilai)
```

## Menjalankan

Tidak ada langkah build.

```
python3 -m http.server 8000 --directory web
```

Buka http://localhost:8000.

## Palet warna

Diambil dari logo.

| Token | Hex | Pemakaian |
| --- | --- | --- |
| ink-900 | #22292B | latar header dan footer, teks utama |
| paper-100 | #F4F1EB | latar halaman |
| ember-500 | #D46B42 | aksen, indikator level (bukan teks kecil) |
| ember-700 | #A94A25 | tautan dan tombol utama |

Skala lengkap dan catatan kontras ada di `web/css/tokens.css`.

## Aturan yang dijaga di tampilan

- Setiap halaman memuat sumber (MAGMA Indonesia, PVMBG), waktu publikasi dan pembaruan, dan pernyataan bahwa VULKARA bukan kanal peringatan resmi (`web/js/layout.js`).
- Teks rekomendasi PVMBG ditampilkan apa adanya. Keputusan petugas ditampilkan terpisah dan berlabel bukan informasi PVMBG.
- Data kedaluwarsa diberi peringatan dan tidak disajikan sebagai kondisi terkini.
- Data contoh diberi banner "DATA CONTOH". Hapus banner dan `data-contoh.js` saat data MAGMA tersambung.
- Tidak memakai logo PVMBG, Badan Geologi, atau ESDM, dan tidak ada klaim "aman".
- Semua data dimasukkan ke halaman lewat `textContent`, bukan `innerHTML`. Setiap halaman memakai Content Security Policy yang ketat.
- Tanpa CDN dan tanpa font eksternal.

## Keamanan

- Kredensial MAGMA hanya di server, lewat variabel lingkungan. Jangan commit `.env`.
- Halaman petugas pada kerangka ini belum dilindungi login. Jangan di-host di server publik.

## Langkah berikutnya

1. Backend (FastAPI) dan penarik data MAGMA dengan versi, hash, dan cache.
2. Antrean tinjau otomatis dari perubahan versi.
3. Login dan peran, penyimpanan keputusan, log audit append-only.
4. Mengganti `data-contoh.js` dengan panggilan ke backend.

## Lisensi

Belum ditetapkan. Hak ekonomi karya lomba dialihkan ke PVMBG, jadi tanyakan ke panitia sebelum memilih lisensi atau membuka repositori ini.
