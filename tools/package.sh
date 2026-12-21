#!/usr/bin/env bash
# Puts the release files in one folder:
#   fo3_linux.zip   the plugin for a manual install: Data/fose/plugins/fo3_linux.dll
#                   and fo3_linux.ini, plus its README, to unpack into the game folder
#
# FLM-Manager's AppImage is built separately (manager/build_appimage.sh).
#
# Usage: bash tools/package.sh <build folder> <output folder>

set -euo pipefail
export LC_ALL=C

die() {
    printf 'package: %s\n' "$1" >&2
    exit 1
}

[ "$#" -eq 2 ] || die "usage: bash tools/package.sh <build folder> <output folder>"
command -v zip >/dev/null 2>&1 || die "missing command: zip"

repo=$(cd -- "$(dirname -- "$0")/.." && pwd) || die "cannot find the repository"
build=$(cd -- "$1" && pwd) || die "no such folder: $1"
mkdir -p -- "$2"
out=$(cd -- "$2" && pwd) || die "cannot enter $2"
work=$(mktemp -d "${TMPDIR:-/tmp}/flm_package.XXXXXX")
trap 'rm -rf -- "$work"' EXIT

dll=$build/Fallout_3/fo3_linux.dll
[ -f "$dll" ] || die "missing $dll; build first"

mkdir -p -- "$work/fo3/Data/fose/plugins"
cp -- "$dll" "$work/fo3/Data/fose/plugins/"
cp -- "$repo/Fallout_3/fo3_linux.ini" "$work/fo3/Data/fose/plugins/"
cp -- "$repo/Fallout_3/README.md" "$work/fo3/fo3_linux_README.md"
rm -f -- "$out/fo3_linux.zip"
(cd -- "$work/fo3" && zip -qr "$out/fo3_linux.zip" .)
printf 'Packaged %s\n' "$out/fo3_linux.zip"
