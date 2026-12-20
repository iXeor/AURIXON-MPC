#!/usr/bin/env bash
# AURIXON Preset Converter - CLI launcher (macOS / Linux)
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
PY="${PYTHON:-python3}"
if ! "$PY" -c 'import zstandard, cbor2' >/dev/null 2>&1; then
  echo "Installing converter dependencies..."
  "$PY" -m pip install -r requirements.txt
fi
exec "$PY" converter.py "$@"
