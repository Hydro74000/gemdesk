#!/usr/bin/env bash
set -euo pipefail

XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
BIN_DIR="$HOME/.local/bin"

echo "==> Désinstallation de goomini…"

if command -v systemctl >/dev/null 2>&1; then
  systemctl --user disable --now goomini.service 2>/dev/null || true
fi

rm -f \
  "$BIN_DIR/goomini" \
  "$XDG_DATA_HOME/applications/org.goomini.desktop" \
  "$XDG_DATA_HOME/applications/org.goomini.hud.desktop" \
  "$XDG_DATA_HOME/applications/org.goomini.hud-new.desktop" \
  "$XDG_DATA_HOME/icons/hicolor/scalable/apps/org.goomini.svg" \
  "$XDG_DATA_HOME/krunner/dbusplugins/plasma-runner-goomini.desktop" \
  "$XDG_DATA_HOME/kio/servicemenus/goomini-servicemenu.desktop" \
  "$XDG_DATA_HOME/kio/servicemenus/goomini-project-servicemenu.desktop" \
  "$XDG_CONFIG_HOME/systemd/user/goomini.service"

if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload || true
fi

if command -v kpackagetool6 >/dev/null 2>&1; then
  kpackagetool6 -t Plasma/Applet -r org.goomini.quota 2>/dev/null || true
fi

if command -v kbuildsycoca6 >/dev/null 2>&1; then
  kbuildsycoca6 --noincremental 2>/dev/null || true
fi

echo "==> Désinstallation terminée."
