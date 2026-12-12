#!/usr/bin/env bash
# Jalankan VULKARA lokal dalam mode SIMULASI dengan data demo.
set -euo pipefail
cd "$(dirname "$0")"
export VULKARA_ENV=dev VULKARA_MODE_DATA=simulasi
.venv/bin/python -m app.cli seed-demo
exec .venv/bin/uvicorn app.main:app_factory --factory --host 127.0.0.1 --port "${PORT:-8000}"
