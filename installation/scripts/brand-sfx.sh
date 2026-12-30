#!/bin/bash
# Pick this video's brand sound kit (BRAND.md 효과음) into <video>/02_Work/public/sfx/ and src/brand/sfx-picks.ts.
# Sounds are no longer a fixed list: sfx-pick.sh ranks the whole SFX library (Kenney CC0, Openverse CC0, files the
# user added; listened to by sfx-index.sh) against the roles in brand/sfx-roles.json and draws each video's own set;
# roles that must fit length / direction / rhythm are rendered from the earshot bank with a fresh preset and seed.
# Picks are kept once made. Usage: installation/scripts/brand-sfx.sh <video>/02_Work [--reroll [role ...]]
here="$(cd "$(dirname "$0")" && pwd)"
exec "$here/sfx-pick.sh" "$@"
