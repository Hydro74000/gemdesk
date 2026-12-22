# Goomini

[![CI](https://github.com/Hydro74000/goomini/actions/workflows/ci.yml/badge.svg)](https://github.com/Hydro74000/goomini/actions/workflows/ci.yml)
[![Release](https://github.com/Hydro74000/goomini/actions/workflows/release.yml/badge.svg)](https://github.com/Hydro74000/goomini/actions/workflows/release.yml)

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
- **Menu contextuel Dolphin** : envoyer des fichiers/dossiers vers Goomini, analyser/résumer ou ouvrir un dossier comme projet.
- **Widget Plasma 6 (Plasmoid `org.goomini.quota`)** : affichage du quota 5h dans le panneau + popup détaillé (fenêtres 5h & hebdomadaire) et boutons d'ouverture rapide.
- **Service `systemd --user`** : lancement automatique en arrière-plan pour disposer instantanément du systray, du HUD et de KRunner.
- **Zéro dépendance PyPI externe** : fonctionne directement avec `/usr/bin/python3` et `PySide6` sur Bazzite/Fedora Kinoite.

## Installation utilisateur (sans modifier le système immutable)

```bash
chmod +x scripts/install.sh scripts/uninstall.sh bin/goomini
./scripts/install.sh
```

Pour activer le démarrage automatique en arrière-plan :

```bash
systemctl --user enable --now goomini.service
```

## Utilisation CLI

```bash
goomini                  # Ouvre ou ramène la fenêtre principale
goomini --toggle-hud     # Affiche / masque le HUD rapide (reprend la discussion)
goomini --hud-new        # Ouvre le HUD sur une NOUVELLE conversation
goomini --toggle-hud-new # Affiche / masque le HUD sur une nouvelle conversation
goomini --ask "Bonjour"  # Envoie une question à l'instance active (ou démarre)
goomini --capture        # Capture une région d'écran (Spectacle) vers le HUD
goomini --usage          # Affiche les quotas agy en JSON
goomini --minimized      # Démarre réduit dans le systray
goomini --install-integrations # Installe les intégrations KDE (utile depuis l'AppImage)
goomini --quit           # Quitte proprement l'instance
```

## Raccourcis globaux Wayland

Dans **Configuration du système → Raccourcis → Applications** :
- **Goomini HUD** (`Meta+Shift+G`) : barre rapide sur la discussion active.
- **Goomini HUD (Nouvelle discussion)** (`Meta+Ctrl+G`) : barre rapide sur une nouvelle conversation.

## Empaquetage AppImage

```bash
./packaging/build_appimage.sh
```

Produit `dist/Goomini-0.1.0-x86_64.AppImage` embarquant Python, PySide6/Qt 6, QML, `dbus-python`, GLib et toutes les intégrations KDE (seul `agy-cli` reste externe, et reste mis à jour directement depuis Paramètres → « Mettre à jour agy »).

L'AppImage embarque les métadonnées **AppStream** (`org.goomini.metainfo.xml`), `X-AppImage-Version` et les informations **zsync** (`gh-releases-zsync`) : compatible nativement avec **Gear Lever**, **AppImageUpdate**, **Zap** et **AM**.

### Canaux de release & Gear Lever

| Déclencheur | Canal GitHub | Fichiers publiés | Statut GitHub | Update info embarquée |
|---|---|---|---|---|
| Branche `main` | `stable` | `Goomini-X.Y.Z-x86_64.AppImage` + `.zsync` + `.sha256` | Tag `vX.Y.Z` (**latest**) | `gh-releases-zsync\|Hydro74000\|goomini\|latest\|Goomini-*-x86_64.AppImage.zsync` |
| Tag `vX.Y.Z` | `stable` | `Goomini-X.Y.Z-x86_64.AppImage` + `.zsync` + `.sha256` | Tag `vX.Y.Z` (**latest**) | `gh-releases-zsync\|Hydro74000\|goomini\|latest\|Goomini-*-x86_64.AppImage.zsync` |
| Branches `devel`, `dev`, `next`, `beta`, `nightly` | `unstable` | `Goomini-<ver>-x86_64.AppImage` + `.zsync` + `.sha256` | Tag `vX.Y.Z-unstable.<date>.<run>.<sha>` (**pre-release**, toujours en tête de liste) | `gh-releases-zsync\|Hydro74000\|goomini\|latest-pre\|Goomini-*-x86_64.AppImage.zsync` |
| Tag `vX.Y.Z-alpha/beta/rc.*` | `unstable` | `Goomini-X.Y.Z-...-x86_64.AppImage` + `.zsync` + `.sha256` | Tag `vX.Y.Z-...` (**pre-release**) | `gh-releases-zsync\|Hydro74000\|goomini\|latest-pre\|Goomini-*-x86_64.AppImage.zsync` |

**Pattern de fichier unique Gear Lever (commun à tous les canaux) :** `Goomini-*-x86_64.AppImage`

## Tests

```bash
/usr/bin/python3 -m unittest discover -s tests -v
```

## Désinstallation

```bash
./scripts/uninstall.sh
```
