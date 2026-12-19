#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULT_VERSION="$(sed -n 's/^__version__ = "\([^"]*\)"/\1/p' "$ROOT_DIR/gemdesk/__init__.py")"
VERSION="${VERSION:-${DEFAULT_VERSION:-0.1.1}}"
CHANNEL="${CHANNEL:-stable}"   # stable | prerelease
ARCH="${ARCH:-x86_64}"
BUILD_DATE="$(date -u +%Y-%m-%d)"

case "$CHANNEL" in
  stable)
    UPDATE_TAG="latest"
    ;;
  prerelease)
    UPDATE_TAG="latest-pre"
    ;;
  *)
    echo "Canal invalide : '$CHANNEL' (attendu: stable ou prerelease)" >&2
    exit 1
    ;;
esac

PYTHON_BIN="${PYTHON_BIN:-}"
if [ -z "$PYTHON_BIN" ]; then
  if [ -x /usr/bin/python3 ]; then
    PYTHON_BIN=/usr/bin/python3
  else
    PYTHON_BIN="$(command -v python3)"
  fi
fi

BUILD_DIR="$ROOT_DIR/.build"
APPDIR="$BUILD_DIR/AppDir"
DIST_DIR="$ROOT_DIR/dist"
OUT_BASENAME="Gemdesk-${VERSION}-${CHANNEL}-${ARCH}.AppImage"
OUT_IMAGE="$DIST_DIR/${OUT_BASENAME}"
OUT_ZSYNC="${OUT_IMAGE}.zsync"
OUT_SHA="${OUT_IMAGE}.sha256"
CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/gemdesk-build"
APPIMAGETOOL="$CACHE_DIR/appimagetool-${ARCH}.AppImage"

GITHUB_REPO="${GITHUB_REPOSITORY:-Hydro74000/gemdesk}"
REPO_OWNER="${GITHUB_REPO%%/*}"
REPO_NAME="${GITHUB_REPO#*/}"
UPDATE_INFO="gh-releases-zsync|${REPO_OWNER}|${REPO_NAME}|${UPDATE_TAG}|Gemdesk-*-${CHANNEL}-${ARCH}.AppImage.zsync"

mkdir -p "$BUILD_DIR" "$DIST_DIR" "$CACHE_DIR"

echo "==> [1/5] Préparation de l'environnement PyInstaller (${PYTHON_BIN}, v${VERSION} [${CHANNEL}])…"
if [ ! -x "$BUILD_DIR/venv/bin/pyinstaller" ]; then
  "$PYTHON_BIN" -m venv --system-site-packages "$BUILD_DIR/venv"
  "$BUILD_DIR/venv/bin/pip" install --upgrade pip pyinstaller
fi

echo "==> [2/5] Compilation PyInstaller (onedir)…"
rm -rf "$BUILD_DIR/pyi-work" "$BUILD_DIR/pyi-dist" "$APPDIR"
"$BUILD_DIR/venv/bin/pyinstaller" \
  --noconfirm \
  --clean \
  --workpath "$BUILD_DIR/pyi-work" \
  --distpath "$BUILD_DIR/pyi-dist" \
  "$ROOT_DIR/packaging/gemdesk.spec"

echo "==> [3/5] Assemblage de l'AppDir (desktop + icône + AppStream metadata)…"
mkdir -p \
  "$APPDIR/usr/bin" \
  "$APPDIR/usr/share/applications" \
  "$APPDIR/usr/share/icons/hicolor/scalable/apps" \
  "$APPDIR/usr/share/metainfo"

cp -a "$BUILD_DIR/pyi-dist/gemdesk/"* "$APPDIR/usr/bin/"
cp "$ROOT_DIR/packaging/AppRun" "$APPDIR/AppRun"
chmod +x "$APPDIR/AppRun"

# Desktop entry stamped with X-AppImage-Version for Gear Lever & desktop integration.
# Using 3-segment rDNS ID org.gemdesk.app satisfies appstreamcli AND appimagetool with 0 warnings.
cp "$ROOT_DIR/integrations/desktop/org.gemdesk.desktop" "$APPDIR/org.gemdesk.app.desktop"
printf '\nX-AppImage-Version=%s\n' "$VERSION" >> "$APPDIR/org.gemdesk.app.desktop"
cp "$APPDIR/org.gemdesk.app.desktop" "$APPDIR/usr/share/applications/org.gemdesk.app.desktop"

# AppStream metadata stamped with version, date, and channel.
sed \
  -e "s/__VERSION__/${VERSION}/g" \
  -e "s/__DATE__/${BUILD_DATE}/g" \
  -e "s/__CHANNEL__/${CHANNEL}/g" \
  "$ROOT_DIR/integrations/metainfo/org.gemdesk.metainfo.xml" \
  > "$APPDIR/usr/share/metainfo/org.gemdesk.app.appdata.xml"

if command -v appstreamcli >/dev/null 2>&1; then
  appstreamcli validate-tree --no-net "$APPDIR"
fi

# Icons (SVG + 256px PNG for .DirIcon)
cp "$ROOT_DIR/integrations/icons/org.gemdesk.svg" "$APPDIR/org.gemdesk.svg"
cp "$ROOT_DIR/integrations/icons/org.gemdesk.svg" "$APPDIR/usr/share/icons/hicolor/scalable/apps/org.gemdesk.svg"
if command -v rsvg-convert >/dev/null 2>&1; then
  rsvg-convert -w 256 -h 256 "$ROOT_DIR/integrations/icons/org.gemdesk.svg" -o "$APPDIR/org.gemdesk.png"
  ln -sf "org.gemdesk.png" "$APPDIR/.DirIcon"
elif command -v magick >/dev/null 2>&1; then
  magick -background none "$ROOT_DIR/integrations/icons/org.gemdesk.svg" -resize 256x256 "$APPDIR/org.gemdesk.png"
  ln -sf "org.gemdesk.png" "$APPDIR/.DirIcon"
else
  ln -sf "org.gemdesk.svg" "$APPDIR/.DirIcon"
fi

echo "==> [4/5] Génération de l'AppImage + updateinfo zsync (${UPDATE_INFO})…"
if [ ! -x "$APPIMAGETOOL" ]; then
  echo "    Téléchargement d'appimagetool (${ARCH})…"
  curl -fsSL "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage" -o "$APPIMAGETOOL"
  chmod +x "$APPIMAGETOOL"
fi

rm -f "$OUT_IMAGE" "$OUT_ZSYNC" "$OUT_SHA"
(
  cd "$DIST_DIR"
  ARCH="$ARCH" "$APPIMAGETOOL" \
    --appimage-extract-and-run \
    -u "$UPDATE_INFO" \
    "$APPDIR" \
    "$OUT_IMAGE"
)
chmod +x "$OUT_IMAGE"

echo "==> [5/5] Vérification zsync & empreinte SHA-256…"
if [ ! -f "$OUT_ZSYNC" ] && command -v zsyncmake >/dev/null 2>&1; then
  zsyncmake -u "$OUT_BASENAME" -o "$OUT_ZSYNC" "$OUT_IMAGE"
fi
if [ -f "$OUT_ZSYNC" ]; then
  echo "    zsync : $OUT_ZSYNC"
else
  echo "    WARN: zsyncmake absent, fichier .zsync non généré localement."
fi
(cd "$DIST_DIR" && sha256sum "$OUT_BASENAME" > "$OUT_SHA")

echo "==> Terminé :"
ls -lh "$OUT_IMAGE" "$OUT_SHA" $([ -f "$OUT_ZSYNC" ] && echo "$OUT_ZSYNC" || true)
