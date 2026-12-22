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
  "$XDG_DATA_HOME/applications/org.goomini.dictate.desktop" \
  "$XDG_DATA_HOME/applications/org.goomini.dictate-edit.desktop" \
  "$XDG_DATA_HOME/icons/hicolor/scalable/apps/org.goomini.svg" \
  "$XDG_DATA_HOME/krunner/dbusplugins/plasma-runner-goomini.desktop" \
  "$XDG_DATA_HOME/kio/servicemenus/goomini-servicemenu.desktop" \
  "$XDG_DATA_HOME/kio/servicemenus/goomini-project-servicemenu.desktop" \
  "$XDG_CONFIG_HOME/systemd/user/goomini.service"

rm -rf "$XDG_DATA_HOME/nautilus/scripts/Goomini"

# Clean GNOME custom keybindings registered by Goomini (preserve all user shortcuts)
if command -v gsettings >/dev/null 2>&1; then
  CUR="$(gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings 2>/dev/null || true)"
  if [ -n "$CUR" ] && { [[ "$CUR" == *goomini-hud* ]] || [[ "$CUR" == *goomini-dictate* ]]; }; then
    UPDATED="$(python3 - "$CUR" <<'PY'
import ast, sys
raw = sys.argv[1].strip()
if raw.startswith("@as "):
    raw = raw[4:].strip()
try:
    items = [str(x) for x in ast.literal_eval(raw)]
except Exception:
    items = []
drop = {
    "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/goomini-hud/",
    "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/goomini-hud-new/",
    "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/goomini-dictate/",
    "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/goomini-dictate-edit/",
}
kept = [x for x in items if x not in drop]
print("@as []" if not kept else "[" + ", ".join(repr(x) for x in kept) + "]")
PY
)"
    gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "$UPDATED" 2>/dev/null || true
  fi
fi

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
