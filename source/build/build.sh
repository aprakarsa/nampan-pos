#!/bin/sh
# Builds the app and the installer. Usage: build.sh <python> <work folder> <output folder>
set -e
cd "$(dirname "$0")/.."
mkdir -p "$2" "$3"
WORK="$(cygpath -am "$2")"
OUT="$(cygpath -am "$3")"
export WORK
"$1" build/prepare.py "$WORK"
"$1" -m PyInstaller --noconfirm --clean --log-level WARN --distpath "$WORK/dist" --workpath "$WORK/tmp" build/nampan.spec
MSYS2_ARG_CONV_EXCL='*' "$LOCALAPPDATA/Programs/Inno Setup 6/ISCC.exe" /Qp "/DWork=$(cygpath -w "$WORK")" "/DOut=$(cygpath -w "$OUT")" "$(cygpath -w build/installer.iss)"
ls -l "$OUT"
