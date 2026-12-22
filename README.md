# Goomini

[![CI](https://github.com/Hydro74000/goomini/actions/workflows/ci.yml/badge.svg)](https://github.com/Hydro74000/goomini/actions/workflows/ci.yml)
[![Release](https://github.com/Hydro74000/goomini/actions/workflows/release.yml/badge.svg)](https://github.com/Hydro74000/goomini/actions/workflows/release.yml)

Native desktop integration for **Linux (KDE Plasma 6 & GNOME / Wayland)** powered by Gemini via **`agy-cli`** and the **ACP** protocol (`agy acp`, JSON-RPC 2.0).

## Screenshots

### Full UI
![Goomini Full UI](docs/screenshots/full-ui.png)

### Floating chat window (full conversation & interactive questions)
![Goomini Floating Window](docs/screenshots/floating-chat.png)

### Quick HUD (Spotlight-style bar)
![Goomini Quick HUD](docs/screenshots/hud-compact.png)

## Features

- **Main window (PySide6 / Qt 6 QML)**:
  - **8 languages (auto-detect + live switching)**: `FR`, `EN`, `DE`, `NL`, `ES`, `PT`, `日本語`, `繁體中文` (ID-based JSON catalogs in `goomini/i18n/`).
  - **Auto / Light / Dark** theme (follows `~/.config/kdeglobals` or XDG Portal / GNOME by default), toggleable in one click from the header.
  - **Compact 5-tab Settings dialog** (*General*, *Appearance*, *Dictation*, *Desktop*, *Account & Updates*) with **live UI zoom** (`75%`–`150%`, `Ctrl++` / `Ctrl+-` / `Ctrl+0`) and full persistence in `~/.config/goomini/settings.json` (window size/position, collapsed sidebar, zoom, theme).
  - **Collapsible sidebar** (`Ctrl+B`) that folds into an icon rail with hover tooltips.
  - **Multi-session execution & message queue**: switching conversations never cancels running turns (`● Running` and `+N` badges), queue messages (`Enter`) or push immediately (`Ctrl+Enter`).
  - **Native fork (`/fork`)**, inline rename, and immediate deletion of conversations.
  - Discrete live selectors in the input bar: model, reasoning effort (`low` / `medium` / `high` / `xhigh`), and permission mode (`default`, `accept-edits`, `auto`, `plan`).
  - Rich selectable/copyable Markdown streaming, live thinking preview line even when collapsed, `update_steps` checklists expanded by default, and tool cards with diff previews.
  - **Interactive questions (`ask_question`)** with single/multi-select choices, *Recommended* badges, and an *Other (free text)* field.
  - **`agy` memory manager** (system & project scope) with one-click promotion from any message.
  - **Gemini Web mode (PWA)**: reuses and focuses a single window (KWin 6 D-Bus / GNOME / `wmctrl`) with clean `Task ↔ Web` context transfer.
  - Interactive ACP permission prompts (`session/request_permission`) and **clickable desktop notifications** (KDE Plasma 6 & GNOME: clicking reopens Goomini on the matching conversation).
  - Attachments (drag & drop, files, folders), **direct image paste (`Ctrl+V`)**, **Wayland clipboard** (`wl-paste`), and **screenshots** (Spectacle / `gnome-screenshot` / XDG Portal).
- **Quick Write voice dictation**:
  - **Dictate anywhere** (`Meta+Alt+D` / `goomini --dictate`) into any focused app with a non-focus-stealing floating pill, plus **voice-edit selected text** (`Meta+Alt+E` / `goomini --dictate-edit`) via Wayland primary selection.
  - **In-app dictation**: left-click the microphone icon in the main window or HUD to transcribe directly into the prompt box; right-click to attach raw WAV audio as an ACP `audio` block.
  - **Gemini by default** via ephemeral, isolated ACP sessions (never clutters chat history or executes tools), with optional **Clean up dictation** (removes filler words, fixes punctuation and phrasing).
  - **Optional local Whisper (not default, not bundled)**: supports external `whisper-cli` (`whisper.cpp`), `faster-whisper`, or `whisper`, with on-demand GGML model downloads into `~/.cache/goomini/whisper/`.
  - **Auto-paste with safe fallback**: injects `Ctrl+V` via `wtype`, `ydotool` (when `ydotoold` is running), or `xdotool` (X11), always falling back to clipboard + notification.
- **Quick HUD & floating window**: global-shortcut Spotlight-style bar (`Meta+Shift+G` to resume, `Meta+Ctrl+G` for a new conversation), seamless switching **compact bar ↔ floating chat ↔ Full UI**.
- **System tray**: live status dot (green / blue / orange permission / red offline), quota summary, Google account switching, and quick actions (including dictation).
- **KDE Plasma 6 integrations**: **KRunner** plugin (`gem <question>`, `ai <question>`, `? <question>`), **Dolphin** context menus, **Plasmoid** `org.goomini.quota`.
- **GNOME integrations (zero-touch)**: global shortcuts auto-registered via `gsettings` (`<Super><Shift>g`, `<Super><Control>g`, `<Super><Alt>d`, `<Super><Alt>e`) and **Nautilus** right-click scripts.
- **`systemd --user` service**: optional background startup for instant access.
- **Zero external PyPI dependencies**: runs directly with `/usr/bin/python3` and `PySide6` on Bazzite / Fedora Kinoite / Silverblue.

## User-local Installation (immutable-friendly)

```bash
chmod +x scripts/install.sh scripts/uninstall.sh bin/goomini
./scripts/install.sh
```

To enable background autostart:

```bash
systemctl --user enable --now goomini.service
```

## CLI Usage

```bash
goomini                        # Open or focus the main window
goomini --toggle-hud           # Toggle the quick HUD (resumes active conversation)
goomini --hud-new              # Open the HUD on a NEW conversation
goomini --toggle-hud-new       # Toggle the HUD on a new conversation
goomini --dictate              # Start/stop global voice dictation (Quick Write)
goomini --dictate-edit         # Voice-edit the currently highlighted text
goomini --ask "Hello"          # Send a prompt to the running instance (or start)
goomini --capture              # Capture a screen region and send to the HUD
goomini --usage                # Print agy quota usage as JSON
goomini --minimized            # Start minimized to the system tray
goomini --install-integrations # Install desktop integrations (useful from AppImage)
goomini --quit                 # Gracefully quit the running instance
```

## Global Wayland Shortcuts

Configured under **System Settings → Shortcuts → Applications** (KDE) or **Settings → Keyboard → Custom Shortcuts** (GNOME):
- **Goomini HUD** (`Meta+Shift+G`): `goomini --toggle-hud` (quick bar on active conversation).
- **Goomini HUD (New)** (`Meta+Ctrl+G`): `goomini --toggle-hud-new` (quick bar on a new conversation).
- **Goomini Dictation (anywhere)** (`Meta+Alt+D`): `goomini --dictate` (toggle Quick Write dictation).
- **Goomini Voice Edit** (`Meta+Alt+E`): `goomini --dictate-edit` (rewrite highlighted selection by voice).

## KDE Plasma 6 & GNOME Compatibility

| Feature | KDE Plasma 6 (Wayland) | GNOME (Wayland) |
|---|---|---|
| Full UI, 8 languages, Auto/Light/Dark theme, zoom | ✅ Native (`kdeglobals`) | ✅ Native (XDG Portal / `gsettings`) |
| **HUD & floating window** | ✅ Native (positioned & always-on-top via KWin) | ✅ Supported *(Mutter manages `x/y` placement and may ignore `always-on-top`)* |
| Global shortcuts (HUD & dictation) | ✅ Pre-registered (`X-KDE-Shortcuts`) | ✅ Auto-registered via `gsettings` |
| Clipboard (text & `Ctrl+V` images) | ✅ Native Qt + `wl-paste` | ✅ Native Qt + `wl-paste` |
| Screenshots | ✅ Spectacle | ✅ `gnome-screenshot` / XDG Portal (`org.freedesktop.portal.Screenshot`) |
| Voice dictation (Quick Write) | ✅ PipeWire (`pw-record`) + Gemini / opt-in Whisper | ✅ PipeWire (`pw-record`) + Gemini / opt-in Whisper |
| Auto-paste into focused app | ✅ `ydotool` / `wtype` *(fallback: clipboard + notification)* | ✅ `ydotool` *(fallback: clipboard + notification)* |
| Clickable desktop notifications | ✅ D-Bus + `ActivationToken` (KWin) | ✅ D-Bus + `ActivationToken` (Mutter) |
| System tray | ✅ Native | ✅ With *AppIndicator* extension *(otherwise closing exits cleanly)* |
| File manager context menu | ✅ Dolphin (service menu) | ✅ Nautilus (*right-click → Scripts → Goomini*) |
| Single-window Gemini Web (PWA) focus | ✅ KWin 6 D-Bus script | ✅ With *Window Calls* extension (or `wmctrl` on XWayland) |
| KRunner & quota Plasmoid | ✅ Included | — KDE-only *(not installed on GNOME)* |

## AppImage Packaging

```bash
./packaging/build_appimage.sh
```

Produces `dist/Goomini-0.4.1-x86_64.AppImage` bundling Python, PySide6/Qt 6, QML, `dbus-python`, GLib, and all desktop integrations (only `agy-cli` remains external, and can be updated from *Settings → Account & Updates → Update agy*).

The AppImage includes **AppStream** metadata (`org.goomini.metainfo.xml`), `X-AppImage-Version`, and **zsync** update info (`gh-releases-zsync`): natively compatible with **Gear Lever**, **AppImageUpdate**, **Zap**, and **AM**.

### Release Channels & Gear Lever

| Trigger | GitHub Channel | Published Assets | GitHub Status | Embedded Update Info |
|---|---|---|---|---|
| Branch `main` | `stable` | `Goomini-X.Y.Z-x86_64.AppImage` + `.zsync` + `.sha256` | Tag `vX.Y.Z` (**latest**) | `gh-releases-zsync\|Hydro74000\|goomini\|latest\|Goomini-*-x86_64.AppImage.zsync` |
| Tag `vX.Y.Z` | `stable` | `Goomini-X.Y.Z-x86_64.AppImage` + `.zsync` + `.sha256` | Tag `vX.Y.Z` (**latest**) | `gh-releases-zsync\|Hydro74000\|goomini\|latest\|Goomini-*-x86_64.AppImage.zsync` |
| Branches `devel`, `dev`, `next`, `beta`, `nightly` | `unstable` | `Goomini-<ver>-x86_64.AppImage` + `.zsync` + `.sha256` | Tag `vX.Y.Z-unstable.<date>.<run>.<sha>` (**pre-release**, always at top of list) | `gh-releases-zsync\|Hydro74000\|goomini\|latest-pre\|Goomini-*-x86_64.AppImage.zsync` |
| Tag `vX.Y.Z-alpha/beta/rc.*` | `unstable` | `Goomini-X.Y.Z-...-x86_64.AppImage` + `.zsync` + `.sha256` | Tag `vX.Y.Z-...` (**pre-release**) | `gh-releases-zsync\|Hydro74000\|goomini\|latest-pre\|Goomini-*-x86_64.AppImage.zsync` |

**Single Gear Lever file pattern (all channels):** `Goomini-*-x86_64.AppImage`

## Tests

```bash
/usr/bin/python3 -m unittest discover -s tests -v
```

## Uninstall

```bash
./scripts/uninstall.sh
```
