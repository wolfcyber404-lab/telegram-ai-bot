#!/usr/bin/env bash
# Jalankan bot lokal. Sumber konfigurasi dari .env (tidak di-commit ke git).
set -a
. "$(dirname "$0")/.env"
set +a
export PYTHONPATH="$(dirname "$0")/.libs${PYTHONPATH:+:$PYTHONPATH}"
cd "$(dirname "$0")" || exit 1
exec python3 bot.py
