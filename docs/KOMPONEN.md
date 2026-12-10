# Daftar komponen

Sesuai Ketentuan Teknis 10: nama, versi, sumber, dan jenis lisensi setiap komponen. Semua berlisensi open source yang mengizinkan penggunaan, perubahan, dan pengembangan lanjutan.

Versi di bawah sama dengan `backend/requirements.lock.txt`, yaitu hasil `pip freeze` dari lingkungan bersih yang hanya memasang `backend/requirements.txt`. Sumber semua paket Python adalah PyPI (https://pypi.org/project/NAMA/).

## Komponen sisi server (runtime)

| Komponen | Versi | Lisensi | Peran di VULKARA |
|---|---|---|---|
| annotated-doc | 0.0.7 | MIT | dependensi transitif |
| annotated-types | 0.8.0 | MIT | dependensi transitif |
| anyio | 4.16.0 | MIT | dependensi transitif |
| argon2-cffi | 25.1.0 | MIT | hash PIN |
| argon2-cffi-bindings | 26.2.0 | MIT | dependensi transitif |
| certifi | 2026.11.20 | MPL-2.0 | sertifikat akar untuk TLS (MPL-2.0, dipakai tanpa dimodifikasi) |
| cffi | 2.1.1 | MIT-0 | dependensi transitif |
| click | 8.5.1 | BSD-3-Clause | dependensi transitif |
| fastapi | 0.166.0 | MIT | kerangka API |
| h11 | 0.16.0 | MIT | dependensi transitif |
| httpcore | 1.0.9 | BSD-3-Clause | dependensi transitif |
| httptools | 0.9.0 | MIT | dependensi transitif |
| httpx | 0.29.0 | BSD-3-Clause | klien HTTP ke MAGMA |
| idna | 3.21 | BSD-3-Clause | dependensi transitif |
| opentelemetry-api | 1.46.1 | Apache-2.0 | dependensi transitif |
| pycparser | 3.12 | BSD-3-Clause | dependensi transitif |
| pydantic | 2.14.4 | MIT | validasi input |
| pydantic_core | 2.50.5 | MIT | dependensi transitif |
| python-dotenv | 1.2.4 | BSD-3-Clause | dependensi transitif |
| PyYAML | 6.0.4 | MIT | dependensi transitif |
| segno | 1.6.6 | BSD-3-Clause | pembuat QR SVG |
| SQLAlchemy | 2.1.10 | MIT | akses basis data |
| starlette | 1.10.0 | BSD-3-Clause | dasar FastAPI |
| typing-inspection | 0.4.5 | MIT | dependensi transitif |
| typing_extensions | 4.16.0 | PSF-2.0 | dependensi transitif |
| uvicorn | 0.56.0 | BSD-3-Clause | server ASGI |
| uvloop | 0.24.0 | Apache-2.0 / MIT | dependensi transitif |
| watchfiles | 1.3.0 | MIT | dependensi transitif |
| websockets | 17.4 | BSD-3-Clause | dependensi transitif |

`uvloop` dan `httptools` hanya terpasang di Linux dan macOS. Di Windows tidak dipasang dan aplikasi tetap berjalan.

## Komponen lain

| Komponen | Versi | Lisensi | Keterangan |
|---|---|---|---|
| Python | 3.10 atau lebih baru (diuji di 3.13) | PSF-2.0 | runtime, https://www.python.org |
| SQLite | bawaan Python | domain publik | basis data bawaan, https://sqlite.org |
| Sisi klien (web/) | tanpa pustaka | kode sendiri | HTML, CSS, dan JavaScript biasa. Tidak ada kerangka, CDN, font, atau ikon dari luar. |

## Komponen pengembangan (tidak ikut berjalan di server)

| Komponen | Versi | Lisensi | Keterangan |
|---|---|---|---|
| pytest | 9.2.0 | MIT | pengujian, `backend/requirements-dev.txt` |
| pip-audit | 2.10.1 | Apache-2.0 | pemindai kerentanan dependensi |
| Playwright | tidak dikirim | Apache-2.0 | uji ujung ke ujung di luar repositori |

## Layanan dan data luar

Saat ini hanya API MAGMA (layanan resmi lomba). Tidak ada peta daring, layanan notifikasi, atau dataset pihak ketiga. Jika nanti ditambahkan, wajib dicatat di sini lengkap dengan lisensinya dan, bila bukan open source, persetujuan tertulis panitia.

## Pemindaian kerentanan

Perintah: `pip-audit -r backend/requirements.lock.txt`

Hasil pada 10 Desember 2026: No known vulnerabilities found. Jalankan ulang sebelum pengumpulan dan ganti baris ini dengan hasil terbaru.
