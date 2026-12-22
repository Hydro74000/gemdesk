#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
BIN_DIR="$HOME/.local/bin"

echo "==> Installation de goomini (utilisateur local, compatible Bazzite/Kinoite)…"
mkdir -p \
  "$BIN_DIR" \
  "$XDG_DATA_HOME/applications" \
  "$XDG_DATA_HOME/icons/hicolor/scalable/apps" \
  "$XDG_DATA_HOME/krunner/dbusplugins" \
  "$XDG_DATA_HOME/kio/servicemenus" \
  "$XDG_CONFIG_HOME/systemd/user"

# 1. Launcher binary symlink
chmod +x "$ROOT_DIR/bin/goomini"
ln -sf "$ROOT_DIR/bin/goomini" "$BIN_DIR/goomini"

# 2. App icon
cp "$ROOT_DIR/integrations/icons/org.goomini.svg" "$XDG_DATA_HOME/icons/hicolor/scalable/apps/org.goomini.svg"

# 3. Desktop entries (main app + HUD global shortcut helpers)
cp "$ROOT_DIR/integrations/desktop/org.goomini.desktop" "$XDG_DATA_HOME/applications/org.goomini.desktop"
cp "$ROOT_DIR/integrations/desktop/org.goomini.hud.desktop" "$XDG_DATA_HOME/applications/org.goomini.hud.desktop"
cp "$ROOT_DIR/integrations/desktop/org.goomini.hud-new.desktop" "$XDG_DATA_HOME/applications/org.goomini.hud-new.desktop"

# 4. KRunner DBus plugin
cp "$ROOT_DIR/integrations/krunner/plasma-runner-goomini.desktop" "$XDG_DATA_HOME/krunner/dbusplugins/plasma-runner-goomini.desktop"

# 5. Dolphin context menus
cp "$ROOT_DIR/integrations/dolphin/goomini-servicemenu.desktop" "$XDG_DATA_HOME/kio/servicemenus/goomini-servicemenu.desktop"
cp "$ROOT_DIR/integrations/dolphin/goomini-project-servicemenu.desktop" "$XDG_DATA_HOME/kio/servicemenus/goomini-project-servicemenu.desktop"
chmod +x "$XDG_DATA_HOME/kio/servicemenus/goomini-servicemenu.desktop" "$XDG_DATA_HOME/kio/servicemenus/goomini-project-servicemenu.desktop"

# 6. systemd --user background service
cp "$ROOT_DIR/integrations/systemd/goomini.service" "$XDG_CONFIG_HOME/systemd/user/goomini.service"
if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload || true
  if [ "${GOOMINI_ENABLE_SERVICE:-0}" = "1" ]; then
    systemctl --user enable --now goomini.service || true
  fi
fi

# 7. Plasma 6 Plasmoid (panel widget)
if command -v kpackagetool6 >/dev/null 2>&1; then
  PLASMOID_DIR="$ROOT_DIR/integrations/plasmoid/org.goomini.quota"
  if kpackagetool6 -t Plasma/Applet --show org.goomini.quota >/dev/null 2>&1; then
    kpackagetool6 -t Plasma/Applet -u "$PLASMOID_DIR" || true
  else
    kpackagetool6 -t Plasma/Applet -i "$PLASMOID_DIR" || true
  fi
fi

# 8. Refresh KDE caches
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$XDG_DATA_HOME/applications" || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "$XDG_DATA_HOME/icons/hicolor" 2>/dev/null || true
fi
if command -v kbuildsycoca6 >/dev/null 2>&1; then
  kbuildsycoca6 --noincremental || true
fi

# Ask KRunner to reload its plugins if running
if command -v qdbus-qt6 >/dev/null 2>&1; then
  qdbus-qt6 org.kde.KRunner /App org.kde.krunner.App.reloadConfiguration 2>/dev/null || true
fi

echo "==> Installation terminée !"
echo "    • Lanceur       : $BIN_DIR/goomini"
echo "    • Application   : Menu KDE → Goomini"
echo "    • Raccourci HUD : Goomini HUD (Meta+Shift+G) · Nouvelle conv. : Goomini HUD (Nouvelle) (Meta+Ctrl+G)"
echo "    • KRunner       : tapez 'gem <question>' ou 'ai <question>'"
echo "    • Dolphin       : clic droit → Goomini (Gemini)"
echo "    • Plasmoid      : clic droit sur le panneau → Ajouter des composants → Goomini Quota"
echo "    • Service auto  : systemctl --user enable --now goomini.service"
