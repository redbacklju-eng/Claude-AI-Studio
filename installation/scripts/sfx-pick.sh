#!/bin/bash
# Pick this video's sound effects from the whole SFX library by role (BRAND.md 효과음). See sfx-pick.py.
# Usage: installation/scripts/sfx-pick.sh <video>/02_Work [--reroll [role ...]]
#        installation/scripts/sfx-pick.sh --find "a cash register ching" [--kind sfx|jingle|voice|any] [--top 15]
here="$(cd "$(dirname "$0")" && pwd)"
E="$here/../earshot"
export EARSHOT_HOME="$E/.cache" EARSHOT_OFFLINE=1 EARSHOT_THREADS="${EARSHOT_THREADS:-8}"
exec "$E/.venv/bin/python" "$here/sfx-pick.py" "$@"
