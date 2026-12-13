#!/usr/bin/env bash
# Menjalankan demo SIMULASI di hosting (mis. Render): siapkan data contoh, lalu jalankan server.
# Variabel lingkungan (VULKARA_ENV, VULKARA_MODE_DATA, VULKARA_IZINKAN_SIMULASI, AUDIT_HMAC_KEY) diatur di hosting.
set -euo pipefail
cd "$(dirname "$0")"
export PUBLIC_BASE_URL="${PUBLIC_BASE_URL:-${RENDER_EXTERNAL_URL:-http://127.0.0.1:${PORT:-8000}}}"
python -m app.cli seed-demo
# --proxy-headers + --forwarded-allow-ips: di balik proxy hosting, tanpa ini semua pengunjung tampak ber-IP sama
# (IP proxy), sehingga 5 PIN salah dari siapa pun mengunci masuk untuk SEMUA pengunjung selama 15 menit.
# Aman di Render karena layanan hanya dapat dicapai lewat proxy Render. Jangan dipakai bila server terbuka langsung.
exec uvicorn app.main:app_factory --factory --host 0.0.0.0 --port "${PORT:-8000}" \
  --proxy-headers --forwarded-allow-ips="${FORWARDED_ALLOW_IPS:-*}"
