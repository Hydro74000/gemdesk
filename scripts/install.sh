#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
BIN_DIR="$HOME/.local/bin"

DESKTOP_RAW="$(printf '%s %s' "${XDG_CURRENT_DESKTOP:-}" "${DESKTOP_SESSION:-}" | tr '[:upper:]' '[:lower:]')"
IS_KDE=0
IS_GNOME=0
if [[ "$DESKTOP_RAW" == *kde* || "$DESKTOP_RAW" == *plasma* ]]; then
  IS_KDE=1
elif [[ "$DESKTOP_RAW" == *gnome* || "$DESKTOP_RAW" == *ubuntu* || "$DESKTOP_RAW" == *pop* ]]; then
  IS_GNOME=1
fi

echo "==> Installation de goomini (utilisateur local, compatible Bazzite/Kinoite/Silverblue)…"
mkdir -p \
  "$BIN_DIR" \
  "$XDG_DATA_HOME/applications" \
  "$XDG_DATA_HOME/icons/hicolor/scalable/apps" \
  "$XDG_CONFIG_HOME/systemd/user"

# 1. Launcher binary symlink
chmod +x "$ROOT_DIR/bin/goomini"
ln -sf "$ROOT_DIR/bin/goomini" "$BIN_DIR/goomini"

# 2. App icon
cp "$ROOT_DIR/integrations/icons/org.goomini.svg" "$XDG_DATA_HOME/icons/hicolor/scalable/apps/org.goomini.svg"

# 3. Desktop entries (main app + HUD & Quick Write dictation global shortcut helpers)
cp "$ROOT_DIR/integrations/desktop/org.goomini.desktop" "$XDG_DATA_HOME/applications/org.goomini.desktop"
cp "$ROOT_DIR/integrations/desktop/org.goomini.hud.desktop" "$XDG_DATA_HOME/applications/org.goomini.hud.desktop"
cp "$ROOT_DIR/integrations/desktop/org.goomini.hud-new.desktop" "$XDG_DATA_HOME/applications/org.goomini.hud-new.desktop"
cp "$ROOT_DIR/integrations/desktop/org.goomini.dictate.desktop" "$XDG_DATA_HOME/applications/org.goomini.dictate.desktop"
cp "$ROOT_DIR/integrations/desktop/org.goomini.dictate-edit.desktop" "$XDG_DATA_HOME/applications/org.goomini.dictate-edit.desktop"

# 4. systemd --user background service
cp "$ROOT_DIR/integrations/systemd/goomini.service" "$XDG_CONFIG_HOME/systemd/user/goomini.service"
if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload || true
  if [ "${GOOMINI_ENABLE_SERVICE:-0}" = "1" ]; then
    systemctl --user enable --now goomini.service || true
  fi
fi

# 5. Desktop-specific integrations
if [ "$IS_KDE" = "1" ]; then
  mkdir -p "$XDG_DATA_HOME/krunner/dbusplugins" "$XDG_DATA_HOME/kio/servicemenus"
  cp "$ROOT_DIR/integrations/krunner/plasma-runner-goomini.desktop" "$XDG_DATA_HOME/krunner/dbusplugins/plasma-runner-goomini.desktop"
  cp "$ROOT_DIR/integrations/dolphin/goomini-servicemenu.desktop" "$XDG_DATA_HOME/kio/servicemenus/goomini-servicemenu.desktop"
  cp "$ROOT_DIR/integrations/dolphin/goomini-project-servicemenu.desktop" "$XDG_DATA_HOME/kio/servicemenus/goomini-project-servicemenu.desktop"
  chmod +x "$XDG_DATA_HOME/kio/servicemenus/goomini-servicemenu.desktop" "$XDG_DATA_HOME/kio/servicemenus/goomini-project-servicemenu.desktop"

  if command -v kpackagetool6 >/dev/null 2>&1; then
    PLASMOID_DIR="$ROOT_DIR/integrations/plasmoid/org.goomini.quota"
    if kpackagetool6 -t Plasma/Applet --show org.goomini.quota >/dev/null 2>&1; then
      kpackagetool6 -t Plasma/Applet -u "$PLASMOID_DIR" || true
    else
      kpackagetool6 -t Plasma/Applet -i "$PLASMOID_DIR" || true
    fi
  fi
elif [ "$IS_GNOME" = "1" ]; then
  NAUTILUS_DST="$XDG_DATA_HOME/nautilus/scripts/Goomini"
  mkdir -p "$NAUTILUS_DST"
  for script in "Envoyer vers Goomini" "Analyser avec Goomini" "Ouvrir comme projet Goomini"; do
    cp "$ROOT_DIR/integrations/nautilus/$script" "$NAUTILUS_DST/$script"
    chmod +x "$NAUTILUS_DST/$script"
  done

  if command -v gsettings >/dev/null 2>&1; then
    python3 - "$BIN_DIR/goomini" <<'PY' || true
import sys
from pathlib import Path
sys.path.insert(0, str(Path(".").resolve()))
from goomini.installer import register_gnome_keybindings
ok, msg = register_gnome_keybindings(Path(sys.argv[1]))
print("    • GNOME keybindings:", msg)
PY
  fi
fi

# 6. Refresh desktop caches
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$XDG_DATA_HOME/applications" || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "$XDG_DATA_HOME/icons/hicolor" 2>/dev/null || true
fi
if [ "$IS_KDE" = "1" ]; then
  if command -v kbuildsycoca6 >/dev/null 2>&1; then
    kbuildsycoca6 --noincremental || true
  fi
  if command -v qdbus-qt6 >/dev/null 2>&1; then
    qdbus-qt6 org.kde.KRunner /App org.kde.krunner.App.reloadConfiguration 2>/dev/null || true
  fi
fi

echo "==> Installation terminée !"
echo "    • Lanceur       : $BIN_DIR/goomini"
echo "    • Application   : Menu d'applications → Goomini"
echo "    • Raccourci HUD : Goomini HUD (Meta+Shift+G) · Nouvelle conv. : Goomini HUD (Nouvelle) (Meta+Ctrl+G)"
if [ "$IS_KDE" = "1" ]; then
  echo "    • KRunner       : tapez 'gem <question>' ou 'ai <question>'"
  echo "    • Dolphin       : clic droit → Goomini (Gemini)"
  echo "    • Plasmoid      : clic droit sur le panneau → Ajouter des composants → Goomini Quota"
elif [ "$IS_GNOME" = "1" ]; then
  echo "    • Nautilus      : clic droit → Scripts → Goomini"
fi
echo "    • Service auto  : systemctl --user enable --now goomini.service"
