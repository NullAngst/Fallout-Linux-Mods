#!/usr/bin/env bash
# Builds FLM-Manager-x86_64.AppImage: PyInstaller bundles Python, PyQt6 and
# the app into one folder, 7-Zip's own Linux build goes in beside it for 7z
# and rar archives, and appimagetool packs the folder into the AppImage.
# The build workflow runs this on every push and release; it works the same
# on any Linux with Python 3 and pip.
#
# The fo3_linux plugin must be built first (cmake, see the README), since the
# AppImage carries it.
#
# Usage: bash manager/build_appimage.sh [version] [output folder]
#   version        shown in the app (default: dev)
#   output folder  where the AppImage goes (default: dist)
#
# Needs: python3 with pip (PyQt6, PyInstaller and certifi, a fallback
# certificate store, are installed with pip if missing), curl and tar (for 7-Zip and appimagetool).

set -euo pipefail

version=${1:-dev}
out=${2:-dist}

die() {
    printf 'error: %s\n' "$*" >&2
    exit 1
}

say() {
    printf '==> %s\n' "$*"
}

missing=()
for tool in python3 curl tar; do
    command -v "$tool" >/dev/null 2>&1 || missing+=("$tool")
done
[ "${#missing[@]}" -eq 0 ] || die "missing: ${missing[*]}"

repo=$(cd -- "$(dirname -- "$0")/.." && pwd) || die "cannot find the repository"
mkdir -p -- "$out"
out=$(cd -- "$out" && pwd) || die "cannot enter $out"
work=$(mktemp -d "${TMPDIR:-/tmp}/flm_build.XXXXXX")
trap 'rm -rf -- "$work"' EXIT

# ---- Python packages ----

if ! python3 -c 'import PyQt6.QtWidgets, PyQt6.QtNetwork, PyInstaller, certifi' >/dev/null 2>&1; then
    say "Installing PyQt6, PyInstaller and certifi with pip"
    python3 -m pip install --upgrade PyQt6 pyinstaller certifi ||
        python3 -m pip install --break-system-packages --upgrade PyQt6 pyinstaller certifi ||
        die "pip could not install PyQt6, PyInstaller and certifi"
fi

# ---- The app, with its version written in ----

mkdir -p -- "$work/src"
cp -R -- "$repo/manager/flm_manager" "$work/src/"
printf '__version__ = "%s"\n' "$version" >"$work/src/flm_manager/version.py"
printf 'import sys\nfrom flm_manager.__main__ import run\nsys.exit(run())\n' >"$work/launch.py"

# Every repository file the app reads (the plugin, its ini, the icon, notes)
data_args=()
while IFS= read -r rel; do
    [ -f "$repo/$rel" ] || die "missing $rel (build the plugin first: cmake -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE=cmake/mingw-i686.cmake && cmake --build build)"
    data_args+=(--add-data "$repo/$rel:repo/$(dirname -- "$rel")")
done < <(cd -- "$work/src" && python3 -c 'from flm_manager.games import bundled; print("\n".join(bundled()))')

# ---- 7-Zip, newest Linux x64 build from its GitHub releases ----
# Optional: without it the app uses the system's 7-Zip or bsdtar for 7z and
# rar archives, so a failed fetch is a warning, not a stop.

auth=()
[ -n "${GITHUB_TOKEN:-}" ] && auth=(-H "Authorization: Bearer $GITHUB_TOKEN")
say "Fetching 7-Zip"
if asset=$(curl -fsSL "${auth[@]}" https://api.github.com/repos/ip7z/7zip/releases/latest |
    python3 -c 'import json,sys; print(next(a["browser_download_url"] for a in json.load(sys.stdin)["assets"] if a["name"].endswith("-linux-x64.tar.xz")))' 2>/dev/null) &&
    curl -fsSL --retry 3 -o "$work/7z.tar.xz" "$asset" &&
    mkdir -p -- "$work/7z" && tar -xJf "$work/7z.tar.xz" -C "$work/7z" && [ -x "$work/7z/7zz" ]; then
    data_args+=(--add-data "$work/7z/7zz:repo/tools")
else
    printf 'warning: could not fetch 7-Zip; the AppImage will use the system 7-Zip or bsdtar\n' >&2
fi

say "Bundling with PyInstaller"
python3 -m PyInstaller --noconfirm --clean --windowed --log-level WARN \
    --name flm-manager \
    --paths "$work/src" \
    --hidden-import PyQt6.QtNetwork \
    --hidden-import certifi \
    --collect-data certifi \
    --distpath "$work/dist" --workpath "$work/build" --specpath "$work" \
    "${data_args[@]}" \
    "$work/launch.py"

# PyInstaller drops the executable bit on data files
find "$work/dist/flm-manager" -name 7zz -exec chmod +x {} +

# ---- The AppDir ----

appdir=$work/FLM-Manager.AppDir
mkdir -p -- "$appdir/usr/bin"
cp -R -- "$work/dist/flm-manager" "$appdir/usr/bin/"
cp -- "$repo/manager/flm-manager.png" "$appdir/flm-manager.png"
ln -s flm-manager.png "$appdir/.DirIcon"
cat >"$appdir/flm-manager.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=FLM-Manager
Comment=Set up and mod Fallout 3 and New Vegas on Linux
Exec=flm-manager %U
Icon=flm-manager
Categories=Game;Utility;
MimeType=x-scheme-handler/nxm;
Terminal=false
EOF
cat >"$appdir/AppRun" <<'EOF'
#!/bin/sh
here=$(dirname "$(readlink -f "$0")")
exec "$here/usr/bin/flm-manager/flm-manager" "$@"
EOF
chmod +x "$appdir/AppRun"

# ---- Pack it ----

tool=$(command -v appimagetool 2>/dev/null || true)
if [ -z "$tool" ]; then
    say "Fetching appimagetool (continuous build)"
    tool=$work/appimagetool
    curl -fL --retry 3 -o "$tool" \
        https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage ||
        die "could not download appimagetool"
    chmod +x "$tool"
fi
say "Packing the AppImage"
# Extract-and-run: build machines often have no FUSE
APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 "$tool" --no-appstream "$appdir" "$out/FLM-Manager-x86_64.AppImage" >"$work/appimagetool.log" 2>&1 || {
    cat -- "$work/appimagetool.log" >&2
    die "appimagetool failed"
}
say "Built $out/FLM-Manager-x86_64.AppImage ($version)"
