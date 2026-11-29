#!/usr/bin/env bash
# Build MusicToolbox executable in one command.
# Usage:
#   bash build_exe.sh             # folder build -> dist/MusicToolbox/MusicToolbox.exe + shortcut MusicToolbox.lnk
#   bash build_exe.sh --onefile   # single-file build -> dist/MusicToolbox.exe
#   bash build_exe.sh --open      # also open output folder in file manager
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

ONEFILE=0
OPEN_DIR=0
for arg in "$@"; do
  case "$arg" in
    --onefile) ONEFILE=1 ;;
    --open) OPEN_DIR=1 ;;
    -h|--help)
      echo "Usage: bash build_exe.sh [--onefile] [--open]"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 1
      ;;
  esac
done

run_pyinstaller() {
  if [ -x "$ROOT/.venv/Scripts/pyinstaller.exe" ]; then
    "$ROOT/.venv/Scripts/pyinstaller.exe" "$@"
  elif [ -x "$ROOT/.venv/bin/pyinstaller" ]; then
    "$ROOT/.venv/bin/pyinstaller" "$@"
  elif command -v pyinstaller >/dev/null 2>&1; then
    pyinstaller "$@"
  elif command -v uv >/dev/null 2>&1; then
    uv run pyinstaller "$@"
  else
    echo "PyInstaller not found. Install dependencies first: uv sync --group dev" >&2
    exit 1
  fi
}

IS_WINDOWS=0
case "$(uname -s 2>/dev/null || echo "")" in
  MINGW*|MSYS*|CYGWIN*|Windows_NT) IS_WINDOWS=1 ;;
esac
if [ -x "$ROOT/.venv/Scripts/pyinstaller.exe" ]; then
  IS_WINDOWS=1
fi

if [ "$ONEFILE" -eq 1 ]; then
  if [ "$IS_WINDOWS" -eq 1 ]; then
    DATA_ARG="$ROOT/build/icon.png;."
    ICON_ARG="$ROOT/build/icon.ico"
    OUT_BIN="$ROOT/dist/MusicToolbox.exe"
  else
    DATA_ARG="$ROOT/build/icon.png:."
    ICON_ARG="$ROOT/build/icon.png"
    OUT_BIN="$ROOT/dist/MusicToolbox"
  fi
  run_pyinstaller \
    --noconfirm \
    --clean \
    --onefile \
    --windowed \
    --name MusicToolbox \
    --icon "$ICON_ARG" \
    --add-data "$DATA_ARG" \
    --hidden-import PySide6.QtMultimedia \
    --exclude-module tkinter \
    --exclude-module PySide6.QtWebEngineCore \
    --exclude-module PySide6.QtWebEngineWidgets \
    --exclude-module PySide6.Qt3DCore \
    --exclude-module PySide6.QtQuick \
    --exclude-module PySide6.QtQml \
    --exclude-module PySide6.QtCharts \
    --exclude-module PySide6.QtDataVisualization \
    --exclude-module PySide6.QtPdf \
    "$ROOT/app/main.py"
  OUT_DIR="$ROOT/dist"
else
  run_pyinstaller --noconfirm --clean "$ROOT/build/pyinstaller.spec"
  OUT_DIR="$ROOT/dist/MusicToolbox"
  if [ "$IS_WINDOWS" -eq 1 ]; then
    OUT_BIN="$OUT_DIR/MusicToolbox.exe"
  else
    OUT_BIN="$OUT_DIR/MusicToolbox"
  fi
fi

echo ""
echo "Build complete: $OUT_BIN"

if [ "$IS_WINDOWS" -eq 1 ] && [ -f "$OUT_BIN" ] && command -v powershell.exe >/dev/null 2>&1; then
  WIN_TARGET="$(cygpath -w "$OUT_BIN" 2>/dev/null || printf '%s' "$OUT_BIN")"
  WIN_WORKDIR="$(cygpath -w "$OUT_DIR" 2>/dev/null || printf '%s' "$OUT_DIR")"
  WIN_LINK="$(cygpath -w "$ROOT/MusicToolbox.lnk" 2>/dev/null || printf '%s' "$ROOT/MusicToolbox.lnk")"
  WIN_ICON="$(cygpath -w "$ROOT/build/icon.ico" 2>/dev/null || printf '%s' "$ROOT/build/icon.ico")"
  powershell.exe -NoProfile -Command "
    \$ws = New-Object -ComObject WScript.Shell;
    \$sc = \$ws.CreateShortcut('$WIN_LINK');
    \$sc.TargetPath = '$WIN_TARGET';
    \$sc.WorkingDirectory = '$WIN_WORKDIR';
    if (Test-Path '$WIN_ICON') { \$sc.IconLocation = '$WIN_ICON' };
    \$sc.Save()
  " >/dev/null 2>&1 && echo "Shortcut created: $ROOT/MusicToolbox.lnk" || true

  if [ "$OPEN_DIR" -eq 1 ]; then
    explorer.exe "$WIN_WORKDIR" >/dev/null 2>&1 || true
  fi
elif [ "$OPEN_DIR" -eq 1 ] && command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$OUT_DIR" >/dev/null 2>&1 || true
fi
