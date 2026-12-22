# Goomini

[![CI](https://github.com/Hydro74000/goomini/actions/workflows/ci.yml/badge.svg)](https://github.com/Hydro74000/goomini/actions/workflows/ci.yml)
[![Release](https://github.com/Hydro74000/goomini/actions/workflows/release.yml/badge.svg)](https://github.com/Hydro74000/goomini/actions/workflows/release.yml)

Intégration desktop complète pour **Linux (KDE Plasma 6 & GNOME / Wayland)** autour de Gemini via **`agy-cli`** et le protocole **ACP** (`agy acp`, JSON-RPC 2.0).

## Captures d'écran

### Fenêtre complète (Full UI)
![Goomini Full UI](docs/screenshots/full-ui.png)

### Fenêtre flottante (discussion complète & questions interactives)
![Goomini Fenêtre Flottante](docs/screenshots/floating-chat.png)

### HUD rapide (barre façon Spotlight)
![Goomini HUD rapide](docs/screenshots/hud-compact.png)

## Fonctionnalités

- **Fenêtre principale (PySide6 / Qt 6 QML)** :
  - **8 langues (détection auto + changement en direct)** : `FR`, `EN`, `DE`, `NL`, `ES`, `PT`, `日本語`, `繁體中文` (catalogues JSON par ID dans `goomini/i18n/`).
  - Thème **Auto / Clair / Sombre** (suit automatiquement `~/.config/kdeglobals` ou le portail XDG / GNOME par défaut), basculable en 1 clic depuis l'en-tête.
  - **Paramètres compacts en 4 onglets** (*Général*, *Apparence*, *Bureau*, *Compte & MAJ*) avec **zoom d'interface en direct** (`75%`–`150%`, `Ctrl++` / `Ctrl+-` / `Ctrl+0`) et persistance complète dans `~/.config/goomini/settings.json` (taille/position de fenêtre, panneau latéral replié, zoom, thème).
  - **Panneau latéral rétractable** (`Ctrl+B`) en rail d'icônes avec infobulles au survol.
  - **Exécution multi-sessions & file d'attente** : changer de conversation n'annule jamais une tâche en cours (badges `● En cours` et `+N`), envoi en file (`Entrée`) ou poussée immédiate (`Ctrl+Entrée`).
  - **Fork natif (`/fork`)**, renommage et suppression immédiate des conversations.
  - Sélecteurs discrets en direct dans la barre de saisie : modèle, niveau de raisonnement (`low` / `medium` / `high` / `xhigh`) et mode de permission (`default`, `accept-edits`, `auto`, `plan`).
  - Streaming Markdown riche sélectionnable/copiable, ligne de raisonnement en direct même repliée, checklists `update_steps` dépliées par défaut, cartes d'outils avec aperçu de diffs.
  - **Questions interactives (`ask_question`)** avec choix unique/multiple, badge *Recommandé* et champ *Autre (réponse libre)*.
  - **Gestionnaire de mémoire `agy`** (système & projet) et bouton de promotion directe depuis n'importe quel message.
  - **Mode Gemini Web (PWA)** : réutilise et focalise une fenêtre unique (KWin 6 D-Bus / GNOME / `wmctrl`) avec transfert de contexte propre `Task ↔ Web`.
  - Approbation interactive des permissions ACP (`session/request_permission`) et **notifications bureau cliquables** (KDE Plasma 6 & GNOME : un clic réouvre la fenêtre sur la bonne conversation).
  - Pièces jointes (glisser-déposer, fichiers, dossiers), **collage direct d'images (`Ctrl+V`)**, **presse-papiers Wayland** (`wl-paste`), **captures d'écran** (Spectacle / `gnome-screenshot` / portail XDG) et **dictée vocale PipeWire** (`pw-record` → bloc `audio` ACP).
- **HUD rapide & fenêtre flottante** : barre déclenchée par raccourci global (`Meta+Shift+G` pour reprendre, `Meta+Ctrl+G` pour une nouvelle conversation), bascule fluide **barre rapide ↔ fenêtre flottante ↔ Full UI**.
- **Barre système (systray)** : statut en direct (vert / bleu / orange permission / rouge hors ligne), résumé du quota, changement de compte Google et actions rapides.
- **Intégrations KDE Plasma 6** : plugin **KRunner** (`gem <question>`, `ai <question>`, `? <question>`), menus contextuels **Dolphin**, **Plasmoid** `org.goomini.quota`.
- **Intégrations GNOME (zero-touch)** : raccourcis globaux auto-enregistrés via `gsettings` (`<Super><Shift>g` / `<Super><Control>g`), scripts clic droit **Nautilus**.
- **Service `systemd --user`** : lancement automatique en arrière-plan pour un accès instantané.
- **Zéro dépendance PyPI externe** : fonctionne directement avec `/usr/bin/python3` et `PySide6` sur Bazzite / Fedora Kinoite / Silverblue.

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
goomini                        # Ouvre ou ramène la fenêtre principale
goomini --toggle-hud           # Affiche / masque le HUD rapide (reprend la discussion)
goomini --hud-new              # Ouvre le HUD sur une NOUVELLE conversation
goomini --toggle-hud-new       # Affiche / masque le HUD sur une nouvelle conversation
goomini --ask "Bonjour"        # Envoie une question à l'instance active (ou démarre)
goomini --capture              # Capture une région d'écran vers le HUD
goomini --usage                # Affiche les quotas agy en JSON
goomini --minimized            # Démarre réduit dans le systray
goomini --install-integrations # Installe les intégrations bureau (utile depuis l'AppImage)
goomini --quit                 # Quitte proprement l'instance
```

## Raccourcis globaux Wayland

Dans **Configuration du système → Raccourcis → Applications** (KDE) ou **Paramètres → Clavier → Raccourcis personnalisés** (GNOME) :
- **Goomini HUD** (`Meta+Shift+G`) : `goomini --toggle-hud` (barre rapide sur la discussion active).
- **Goomini HUD (Nouvelle discussion)** (`Meta+Ctrl+G`) : `goomini --toggle-hud-new` (barre rapide sur une nouvelle conversation).

## Compatibilité KDE Plasma 6 & GNOME

| Fonctionnalité | KDE Plasma 6 (Wayland) | GNOME (Wayland) |
|---|---|---|
| Fenêtre complète (Full UI), 8 langues, thème Auto/Clair/Sombre, zoom | ✅ Natif (`kdeglobals`) | ✅ Natif (portail XDG / `gsettings`) |
| **Mode HUD & fenêtre flottante** | ✅ Natif (positionné & au-dessus via KWin) | ✅ Fonctionnel *(Mutter gère lui-même le placement `x/y` et peut ignorer `always-on-top`)* |
| Raccourcis globaux HUD | ✅ Pré-enregistrés (`X-KDE-Shortcuts`) | ✅ Auto-enregistrés via `gsettings` (`<Super><Shift>g` / `<Super><Control>g`) |
| Presse-papiers (texte & images `Ctrl+V`) | ✅ Natif Qt + `wl-paste` | ✅ Natif Qt + `wl-paste` |
| Captures d'écran | ✅ Spectacle | ✅ `gnome-screenshot` / portail XDG (`org.freedesktop.portal.Screenshot`) |
| Dictée vocale | ✅ PipeWire (`pw-record`) | ✅ PipeWire (`pw-record`) |
| Notifications bureau cliquables | ✅ D-Bus + `ActivationToken` (KWin) | ✅ D-Bus + `ActivationToken` (Mutter) |
| Barre système (systray) | ✅ Natif | ✅ Si extension *AppIndicator* installée *(sinon la fermeture quitte proprement l'app)* |
| Menu contextuel fichiers | ✅ Dolphin (service menu) | ✅ Nautilus (*clic droit → Scripts → Goomini*) |
| Focus de la fenêtre unique Gemini Web (PWA) | ✅ Script D-Bus KWin 6 | ✅ Via extension *Window Calls* (ou `wmctrl` sous XWayland) |
| KRunner & Plasmoid quota | ✅ Inclus | — Spécifiques à KDE *(non installés sur GNOME)* |

## Empaquetage AppImage

```bash
./packaging/build_appimage.sh
```

Produit `dist/Goomini-0.4.1-x86_64.AppImage` embarquant Python, PySide6/Qt 6, QML, `dbus-python`, GLib et toutes les intégrations (seul `agy-cli` reste externe, et reste mis à jour directement depuis Paramètres → *Compte & MAJ* → « Mettre à jour agy »).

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
