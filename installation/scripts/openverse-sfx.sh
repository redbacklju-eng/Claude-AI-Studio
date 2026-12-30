#!/bin/bash
# Fetch CC0 sounds from Openverse, keep only what earshot judges good, index them. See openverse-sfx.py.
here="$(cd "$(dirname "$0")" && pwd)"
E="$here/../earshot"
export EARSHOT_HOME="$E/.cache" EARSHOT_OFFLINE=1 EARSHOT_THREADS="${EARSHOT_THREADS:-8}"
exec "$E/.venv/bin/python" "$here/openverse-sfx.py" "$@"
