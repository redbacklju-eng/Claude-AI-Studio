#!/bin/bash
# Listen to the shared SFX library with earshot and (re)write SFX/catalog.json + catalog-emb.npy. See sfx-index.py.
# Usage: installation/scripts/sfx-index.sh [--rebuild]
here="$(cd "$(dirname "$0")" && pwd)"
E="$here/../earshot"
export EARSHOT_HOME="$E/.cache" EARSHOT_OFFLINE=1 EARSHOT_THREADS="${EARSHOT_THREADS:-8}"
exec "$E/.venv/bin/python" "$here/sfx-index.py" "$@"
