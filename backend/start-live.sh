#!/usr/bin/env bash
# Menjalankan VULKARA mode LIVE (data MAGMA asli) di hosting. Tanpa akun demo.
# Wajib diatur sebagai variabel lingkungan RAHASIA di hosting (jangan di repo):
#   VULKARA_ENV=prod, VULKARA_MODE_DATA=live, MAGMA_APP_ID, MAGMA_SECRET_KEY, AUDIT_HMAC_KEY
# Opsional: MAGMA_TOKEN (token bearer dari login sebelumnya) agar mulai ulang tidak memakai jatah login 1x/jam.
set -euo pipefail
cd "$(dirname "$0")"
export PUBLIC_BASE_URL="${PUBLIC_BASE_URL:-${RENDER_EXTERNAL_URL:-http://127.0.0.1:${PORT:-8000}}}"
exec uvicorn app.main:app_factory --factory --host 0.0.0.0 --port "${PORT:-8000}" \
  --proxy-headers --forwarded-allow-ips="${FORWARDED_ALLOW_IPS:-*}"
