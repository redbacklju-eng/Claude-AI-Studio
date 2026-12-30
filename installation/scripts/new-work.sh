#!/bin/bash
# Prepare a video folder for editing: <video>/02_Work (Remotion project) and <video>/01_Output.
# Leaves the user's source files untouched. Safe to re-run: existing files are kept.
#
# Usage: installation/scripts/new-work.sh <video-folder>     e.g. installation/scripts/new-work.sh 08_이름
set -euo pipefail

install_dir="$(cd "$(dirname "$0")/.." && pwd)"
video="$(cd "${1:?usage: new-work.sh <video-folder>}" && pwd)"
work="$video/02_Work"

mkdir -p "$video/01_Output" "$work"/{src,public/recordings,public/sfx,data,tmp}
for f in package.json tsconfig.json remotion.config.ts src/index.ts src/Root.tsx; do
  [ -e "$work/$f" ] || cp "$install_dir/remotion/work-template/$f" "$work/$f"
done
for font in WantedSansVariable.woff2 PretendardVariable.woff2 SUIT-Variable.woff2; do
  [ -e "$work/public/$font" ] || cp "$install_dir/fonts/$font" "$work/public/"
done
# brand code (BRAND.md): theme/*.ts(x) -> src/brand/
brand="$install_dir/../brand/theme"
mkdir -p "$work/src/brand"
for f in "$brand"/*.ts "$brand"/*.tsx; do
  [ -e "$work/src/brand/$(basename "$f")" ] || cp "$f" "$work/src/brand/"
done

# Relative link, so the studio folder can be moved or renamed.
rel="$(python3 -c 'import os,sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$install_dir/remotion/node_modules" "$work")"
[ -e "$work/node_modules" ] || ln -s "$rel" "$work/node_modules"

echo "ready: $work"
