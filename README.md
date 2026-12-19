# Gemdesk

[![CI](https://github.com/Hydro74000/gemdesk/actions/workflows/ci.yml/badge.svg)](https://github.com/Hydro74000/gemdesk/actions/workflows/ci.yml)
[![Release](https://github.com/Hydro74000/gemdesk/actions/workflows/release.yml/badge.svg)](https://github.com/Hydro74000/gemdesk/actions/workflows/release.yml)

Intégration desktop complète pour **Linux / KDE Plasma 6 (Wayland)** autour de Gemini via **`agy-cli`** et le protocole **ACP** (`agy acp`, JSON-RPC 2.0).

## Fonctionnalités

- **Fenêtre principale (PySide6 / Qt 6 QML)** :
  - Palette adaptative lue automatiquement depuis `~/.config/kdeglobals` (Breeze sombre/clair).
  - Gestion multi-conversations : créer, reprendre (`session/load`), rechercher, supprimer.
  - Sélecteurs en direct : modèle, niveau de raisonnement (`low` / `medium` / `high` / `xhigh`), mode (`default`, `accept-edits`, `auto`, `plan`).
  - Streaming Markdown riche, blocs de raisonnement dépliables, cartes d'appels d'outils avec aperçu de diffs.
  - Approbation interactive des permissions ACP (`session/request_permission`) avec notifications KDE.
  - Pièces jointes (glisser-déposer, fichiers, dossiers), **presse-papiers Wayland** (`wl-paste`), **captures Spectacle** (région, fenêtre, plein écran) et **dictée vocale PipeWire** (`pw-record` → bloc `audio` ACP).
- **HUD rapide** (façon Spotlight/KRunner) : barre flottante déclenchée par raccourci global KDE (`Meta+Shift+G` par défaut), réponse streaming intégrée et promotion vers la fenêtre principale.
- **Barre système (systray)** : statut en direct (vert / bleu / orange permission / rouge hors ligne), résumé du quota et actions rapides.
- **Plugin KRunner (D-Bus `org.kde.krunner1`)** : tapez `gem <question>`, `ai <question>`, `? <question>` ou recherchez le titre d'une conversation.
- **Menu contextuel Dolphin** : envoyer des fichiers/dossiers vers Gemdesk, analyser/résumer ou ouvrir un dossier comme projet.
- **Widget Plasma 6 (Plasmoid `org.gemdesk.quota`)** : affichage du quota 5h dans le panneau + popup détaillé (fenêtres 5h & hebdomadaire) et boutons d'ouverture rapide.
- **Service `systemd --user`** : lancement automatique en arrière-plan pour disposer instantanément du systray, du HUD et de KRunner.
- **Zéro dépendance PyPI externe** : fonctionne directement avec `/usr/bin/python3` et `PySide6` sur Bazzite/Fedora Kinoite.

## Installation utilisateur (sans modifier le système immutable)

```bash
chmod +x scripts/install.sh scripts/uninstall.sh bin/gemdesk
./scripts/install.sh
```

Pour activer le démarrage automatique en arrière-plan :

```bash
systemctl --user enable --now gemdesk.service
```

## Utilisation CLI

```bash
gemdesk                  # Ouvre ou ramène la fenêtre principale
gemdesk --toggle-hud     # Affiche / masque le HUD rapide (reprend la discussion)
gemdesk --hud-new        # Ouvre le HUD sur une NOUVELLE conversation
gemdesk --toggle-hud-new # Affiche / masque le HUD sur une nouvelle conversation
gemdesk --ask "Bonjour"  # Envoie une question à l'instance active (ou démarre)
gemdesk --capture        # Capture une région d'écran (Spectacle) vers le HUD
gemdesk --usage          # Affiche les quotas agy en JSON
gemdesk --minimized      # Démarre réduit dans le systray
gemdesk --install-integrations # Installe les intégrations KDE (utile depuis l'AppImage)
gemdesk --quit           # Quitte proprement l'instance
```

## Raccourcis globaux Wayland

Dans **Configuration du système → Raccourcis → Applications** :
- **Gemdesk HUD** (`Meta+Shift+G`) : barre rapide sur la discussion active.
- **Gemdesk HUD (Nouvelle discussion)** (`Meta+Ctrl+G`) : barre rapide sur une nouvelle conversation.

## Empaquetage AppImage

```bash
./packaging/build_appimage.sh
```

Produit `dist/Gemdesk-0.1.0-x86_64.AppImage` embarquant Python, PySide6/Qt 6, QML, `dbus-python`, GLib et toutes les intégrations KDE (seul `agy-cli` reste externe, et reste mis à jour directement depuis Paramètres → « Mettre à jour agy »).

L'AppImage embarque les métadonnées **AppStream** (`org.gemdesk.metainfo.xml`), `X-AppImage-Version` et les informations **zsync** (`gh-releases-zsync`) : compatible nativement avec **Gear Lever**, **AppImageUpdate**, **Zap** et **AM**.

### Canaux de release & Gear Lever

| Déclencheur | Canal | Fichiers publiés | Statut GitHub | Update info embarquée |
|---|---|---|---|---|
| Branche `main` | `stable` | `Gemdesk-<ver>-stable-x86_64.AppImage` + `.zsync` + `.sha256` | Release roulante `stable` (**latest**) | `gh-releases-zsync\|Hydro74000\|gemdesk\|latest\|Gemdesk-*-stable-x86_64.AppImage.zsync` |
| Tag `vX.Y.Z` | `stable` | `Gemdesk-X.Y.Z-stable-x86_64.AppImage` + `.zsync` + `.sha256` | Release `vX.Y.Z` (**latest**) | `gh-releases-zsync\|Hydro74000\|gemdesk\|latest\|Gemdesk-*-stable-x86_64.AppImage.zsync` |
| Branches `dev`, `next`, `beta`, `nightly` | `prerelease` | `Gemdesk-<ver>-prerelease-x86_64.AppImage` + `.zsync` + `.sha256` | Release roulante `prerelease` (**pre-release**) | `gh-releases-zsync\|Hydro74000\|gemdesk\|latest-pre\|Gemdesk-*-prerelease-x86_64.AppImage.zsync` |
| Tag `vX.Y.Z-alpha/beta/rc.*` | `prerelease` | `Gemdesk-X.Y.Z-...-prerelease-x86_64.AppImage` + `.zsync` + `.sha256` | Release `vX.Y.Z-...` (**pre-release**) | `gh-releases-zsync\|Hydro74000\|gemdesk\|latest-pre\|Gemdesk-*-prerelease-x86_64.AppImage.zsync` |

**URLs manuelles Gear Lever (si besoin) :**
- **Stable** : `https://github.com/Hydro74000/gemdesk/releases/download/stable/Gemdesk-*-stable-x86_64.AppImage`
- **Pre-release** : `https://github.com/Hydro74000/gemdesk/releases/download/prerelease/Gemdesk-*-prerelease-x86_64.AppImage`

## Tests

```bash
/usr/bin/python3 -m unittest discover -s tests -v
```

## Désinstallation

```bash
./scripts/uninstall.sh
```
