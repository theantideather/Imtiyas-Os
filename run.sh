#!/usr/bin/env bash
# Start Imtiaz OS on http://localhost:8000 . Pass --reset to reseed the demo data.
set -euo pipefail
cd "$(dirname "$0")"
if [[ "${1:-}" == "--reset" ]]; then python3 -m imtiaz.db; fi
exec python3 -m uvicorn imtiaz.main:app --host "${HOST:-0.0.0.0}" --port "${PORT:-8000}"
