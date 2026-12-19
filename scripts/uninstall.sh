#!/usr/bin/env bash
set -euo pipefail

XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
BIN_DIR="$HOME/.local/bin"

echo "==> Désinstallation de gemdesk…"

if command -v systemctl >/dev/null 2>&1; then
  systemctl --user disable --now gemdesk.service 2>/dev/null || true
fi

rm -f \
  "$BIN_DIR/gemdesk" \
  "$XDG_DATA_HOME/applications/org.gemdesk.desktop" \
  "$XDG_DATA_HOME/applications/org.gemdesk.hud.desktop" \
  "$XDG_DATA_HOME/applications/org.gemdesk.hud-new.desktop" \
  "$XDG_DATA_HOME/icons/hicolor/scalable/apps/org.gemdesk.svg" \
  "$XDG_DATA_HOME/krunner/dbusplugins/plasma-runner-gemdesk.desktop" \
  "$XDG_DATA_HOME/kio/servicemenus/gemdesk-servicemenu.desktop" \
  "$XDG_DATA_HOME/kio/servicemenus/gemdesk-project-servicemenu.desktop" \
  "$XDG_CONFIG_HOME/systemd/user/gemdesk.service"

if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload || true
fi

if command -v kpackagetool6 >/dev/null 2>&1; then
  kpackagetool6 -t Plasma/Applet -r org.gemdesk.quota 2>/dev/null || true
fi

if command -v kbuildsycoca6 >/dev/null 2>&1; then
  kbuildsycoca6 --noincremental 2>/dev/null || true
fi

echo "==> Désinstallation terminée."
