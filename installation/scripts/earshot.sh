#!/bin/bash
# Run earshot (audio listening/critique, MIT) from its own folder, offline, with models kept inside it.
# Usage: installation/scripts/earshot.sh <command> [args]   e.g. earshot.sh critique video.mp4 --video video.mp4
E="$(cd "$(dirname "$0")/../earshot" && pwd)"
export EARSHOT_HOME="$E/.cache" EARSHOT_OFFLINE=1 EARSHOT_THREADS="${EARSHOT_THREADS:-4}"
exec "$E/.venv/bin/python" -m earshot "$@"
