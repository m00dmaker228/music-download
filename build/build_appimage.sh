#!/usr/bin/env bash
# Build MusicToolbox-{version}-x86_64.AppImage and music-toolbox_{version}_amd64.deb
# from the PyInstaller one-folder output. Run from the project root on Linux:
#   uv run pyinstaller build/pyinstaller.spec
#   bash build/build_appimage.sh 0.1.0
set -euo pipefail

VERSION="${1:-0.1.0}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIST="$ROOT/dist"
SRC="$DIST/MusicToolbox"
APPDIR="$DIST/AppDir"
TOOLS="$DIST/tools"

[ -d "$SRC" ] || { echo "dist/MusicToolbox not found — run pyinstaller first" >&2; exit 1; }

# ---------------------------------------------------------------- AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" \
         "$APPDIR/usr/share/icons/hicolor/256x256/apps"
cp -r "$SRC" "$APPDIR/usr/lib_musictoolbox"
cat > "$APPDIR/usr/bin/music-toolbox" <<'EOF'
#!/usr/bin/env bash
HERE="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
exec "$HERE/lib_musictoolbox/MusicToolbox" "$@"
EOF
chmod +x "$APPDIR/usr/bin/music-toolbox"

cat > "$APPDIR/music-toolbox.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Music Toolbox
Comment=Завантаження, теги та обробка аудіо (yt-dlp + ffmpeg)
Exec=music-toolbox
Icon=music-toolbox
Categories=AudioVideo;Audio;
Terminal=false
EOF
cp "$APPDIR/music-toolbox.desktop" "$APPDIR/usr/share/applications/"
cp "$ROOT/build/icon.png" "$APPDIR/music-toolbox.png"
cp "$ROOT/build/icon.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/music-toolbox.png"
cat > "$APPDIR/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
exec "$HERE/usr/lib_musictoolbox/MusicToolbox" "$@"
EOF
chmod +x "$APPDIR/AppRun"

# ---------------------------------------------------------------- AppImage
mkdir -p "$TOOLS"
APPIMAGETOOL="$TOOLS/appimagetool"
if [ ! -x "$APPIMAGETOOL" ]; then
  curl -fsSL -o "$APPIMAGETOOL" \
    "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
  chmod +x "$APPIMAGETOOL"
fi
OUT_APPIMAGE="$DIST/MusicToolbox-${VERSION}-x86_64.AppImage"
# --appimage-extract-and-run works without FUSE (CI containers).
ARCH=x86_64 "$APPIMAGETOOL" --appimage-extract-and-run "$APPDIR" "$OUT_APPIMAGE"
echo "AppImage: $OUT_APPIMAGE"

# ---------------------------------------------------------------- .deb (dpkg-deb)
DEBROOT="$DIST/deb"
rm -rf "$DEBROOT"
mkdir -p "$DEBROOT/DEBIAN" "$DEBROOT/opt/music-toolbox" "$DEBROOT/usr/bin" \
         "$DEBROOT/usr/share/applications" "$DEBROOT/usr/share/icons/hicolor/256x256/apps"
cp -r "$SRC"/. "$DEBROOT/opt/music-toolbox/"
cat > "$DEBROOT/usr/bin/music-toolbox" <<'EOF'
#!/usr/bin/env bash
exec /opt/music-toolbox/MusicToolbox "$@"
EOF
chmod +x "$DEBROOT/usr/bin/music-toolbox"
sed 's#^Exec=.*#Exec=/usr/bin/music-toolbox#' "$APPDIR/music-toolbox.desktop" \
  > "$DEBROOT/usr/share/applications/music-toolbox.desktop"
cp "$ROOT/build/icon.png" "$DEBROOT/usr/share/icons/hicolor/256x256/apps/music-toolbox.png"
SIZE_KB=$(du -sk "$DEBROOT" | cut -f1)
cat > "$DEBROOT/DEBIAN/control" <<EOF
Package: music-toolbox
Version: ${VERSION}
Section: sound
Priority: optional
Architecture: amd64
Installed-Size: ${SIZE_KB}
Depends: libc6, libegl1, libxkbcommon0, libgl1, libfontconfig1, libdbus-1-3
Maintainer: Music Toolbox <noreply@localhost>
Description: Music Toolbox
 Desktop GUI for downloading (yt-dlp), tagging and processing (ffmpeg) music tracks.
EOF
OUT_DEB="$DIST/music-toolbox_${VERSION}_amd64.deb"
dpkg-deb --build --root-owner-group "$DEBROOT" "$OUT_DEB"
echo "deb: $OUT_DEB"
