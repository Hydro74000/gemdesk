"""Cross-mode (repo & AppImage) user-local KDE Plasma 6 integration installer and checker."""

from __future__ import annotations

import ast
import os
import shutil
import stat
import subprocess
from pathlib import Path
from typing import Any

from .config import clean_subprocess_env, detect_desktop_environment, project_root, xdg_config_home, xdg_data_home

GNOME_MEDIA_KEYS_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
GNOME_CUSTOM_KB_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding"
GNOME_KB_BASE = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings"
GNOME_KB_HUD_PATH = f"{GNOME_KB_BASE}/goomini-hud/"
GNOME_KB_HUD_NEW_PATH = f"{GNOME_KB_BASE}/goomini-hud-new/"
GNOME_KB_DICTATE_PATH = f"{GNOME_KB_BASE}/goomini-dictate/"
GNOME_KB_DICTATE_EDIT_PATH = f"{GNOME_KB_BASE}/goomini-dictate-edit/"
NAUTILUS_SCRIPTS = (
    "Envoyer vers Goomini",
    "Analyser avec Goomini",
    "Ouvrir comme projet Goomini",
)


def parse_gsettings_str_list(raw: str) -> list[str]:
    """Parse a gsettings string array output like `@as []` or `['a', 'b']`."""
    text = raw.strip()
    if not text or text == "@as []":
        return []
    if text.startswith("@as "):
        text = text[4:].strip()
    try:
        parsed = ast.literal_eval(text)
        if isinstance(parsed, (list, tuple)):
            return [str(x) for x in parsed if str(x)]
    except (SyntaxError, ValueError):
        pass
    return []


def format_gsettings_str_list(items: list[str]) -> str:
    if not items:
        return "@as []"
    escaped = ", ".join("'" + s.replace("'", "\\'") + "'" for s in items)
    return f"[{escaped}]"


def merge_custom_keybindings(existing_raw: str, additions: list[str]) -> list[str]:
    """Return existing GNOME custom keybinding paths plus additions without duplicates."""
    merged = parse_gsettings_str_list(existing_raw)
    for path in additions:
        if path not in merged:
            merged.append(path)
    return merged


def remove_custom_keybindings(existing_raw: str, removals: list[str]) -> list[str]:
    drop = set(removals)
    return [p for p in parse_gsettings_str_list(existing_raw) if p not in drop]


def register_gnome_keybindings(launcher_path: Path, *, env: dict[str, str] | None = None) -> tuple[bool, str]:
    """Register Goomini HUD global shortcuts in GNOME Settings via gsettings (non-destructive)."""
    if not shutil.which("gsettings"):
        return False, "gsettings introuvable"
    sub_env = env or clean_subprocess_env()
    try:
        cur = subprocess.run(
            ["gsettings", "get", GNOME_MEDIA_KEYS_SCHEMA, "custom-keybindings"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            env=sub_env,
        )
        if cur.returncode != 0:
            return False, (cur.stderr or cur.stdout).strip() or "schema GNOME indisponible"

        merged = merge_custom_keybindings(
            cur.stdout,
            [GNOME_KB_HUD_PATH, GNOME_KB_HUD_NEW_PATH, GNOME_KB_DICTATE_PATH, GNOME_KB_DICTATE_EDIT_PATH],
        )
        specs = (
            (GNOME_KB_HUD_PATH, "Goomini HUD", f"{launcher_path} --toggle-hud", "<Super><Shift>g"),
            (GNOME_KB_HUD_NEW_PATH, "Goomini HUD (Nouvelle)", f"{launcher_path} --toggle-hud-new", "<Super><Control>g"),
            (GNOME_KB_DICTATE_PATH, "Goomini Dictée (partout)", f"{launcher_path} --dictate", "<Super><Alt>d"),
            (GNOME_KB_DICTATE_EDIT_PATH, "Goomini Édition vocale", f"{launcher_path} --dictate-edit", "<Super><Alt>e"),
        )
        for path, name, command, binding in specs:
            schema_path = f"{GNOME_CUSTOM_KB_SCHEMA}:{path}"
            for key, val in (("name", name), ("command", command), ("binding", binding)):
                res = subprocess.run(
                    ["gsettings", "set", schema_path, key, val],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                    env=sub_env,
                )
                if res.returncode != 0:
                    return False, (res.stderr or res.stdout).strip() or f"échec gsettings {key}"

        upd = subprocess.run(
            ["gsettings", "set", GNOME_MEDIA_KEYS_SCHEMA, "custom-keybindings", format_gsettings_str_list(merged)],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            env=sub_env,
        )
        if upd.returncode != 0:
            return False, (upd.stderr or upd.stdout).strip() or "échec mise à jour custom-keybindings"
        return True, "Raccourcis GNOME enregistrés (<Super><Shift>g / <Super><Control>g / <Super><Alt>d / <Super><Alt>e)."
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)


def _bin_dir() -> Path:
    return Path.home() / ".local" / "bin"


def resolve_launcher_target(source_root: Path | None = None) -> tuple[str, Path]:
    """Return ('appimage' | 'repo', path) for ~/.local/bin/goomini."""
    appimage = os.environ.get("APPIMAGE", "").strip()
    if appimage:
        p = Path(appimage).expanduser()
        if p.exists():
            return "appimage", p.resolve()
    root = source_root or project_root()
    return "repo", (root / "bin" / "goomini").resolve()


def expected_files() -> list[tuple[str, Path]]:
    """List (human label, installed path) of all KDE integration artifacts."""
    data = xdg_data_home()
    cfg = xdg_config_home()
    return [
        ("Lanceur goomini", _bin_dir() / "goomini"),
        ("Icône org.goomini", data / "icons" / "hicolor" / "scalable" / "apps" / "org.goomini.svg"),
        ("Application menu KDE", data / "applications" / "org.goomini.desktop"),
        ("Raccourci HUD", data / "applications" / "org.goomini.hud.desktop"),
        ("Raccourci HUD (Nouvelle)", data / "applications" / "org.goomini.hud-new.desktop"),
        ("Raccourci Dictée vocale", data / "applications" / "org.goomini.dictate.desktop"),
        ("Raccourci Édition vocale", data / "applications" / "org.goomini.dictate-edit.desktop"),
        ("Plugin KRunner", data / "krunner" / "dbusplugins" / "plasma-runner-goomini.desktop"),
        ("Menu Dolphin (Fichiers)", data / "kio" / "servicemenus" / "goomini-servicemenu.desktop"),
        ("Menu Dolphin (Dossiers)", data / "kio" / "servicemenus" / "goomini-project-servicemenu.desktop"),
        ("Service systemd --user", cfg / "systemd" / "user" / "goomini.service"),
        ("Plasmoid Goomini Quota", data / "plasma" / "plasmoids" / "org.goomini.quota" / "metadata.json"),
    ]


def check_integrations_status(
    *,
    data_home: Path | None = None,
    config_home: Path | None = None,
    bin_dir: Path | None = None,
    desktop: str | None = None,
) -> dict[str, Any]:
    """Check whether user-local integrations are installed for the current desktop (KDE or GNOME/other)."""
    data = data_home or xdg_data_home()
    cfg = config_home or xdg_config_home()
    bdir = bin_dir or _bin_dir()
    env_desktop = desktop or detect_desktop_environment()
    is_kde = env_desktop == "kde"

    checks = [
        ("Lanceur goomini", bdir / "goomini", True),
        ("Icône org.goomini", data / "icons" / "hicolor" / "scalable" / "apps" / "org.goomini.svg", False),
        ("Application menu", data / "applications" / "org.goomini.desktop", False),
        ("Raccourci HUD", data / "applications" / "org.goomini.hud.desktop", False),
        ("Raccourci HUD (Nouvelle)", data / "applications" / "org.goomini.hud-new.desktop", False),
        ("Raccourci Dictée vocale", data / "applications" / "org.goomini.dictate.desktop", False),
        ("Raccourci Édition vocale", data / "applications" / "org.goomini.dictate-edit.desktop", False),
        ("Service systemd --user", cfg / "systemd" / "user" / "goomini.service", False),
    ]
    if is_kde:
        checks.extend([
            ("Plugin KRunner", data / "krunner" / "dbusplugins" / "plasma-runner-goomini.desktop", False),
            ("Menu Dolphin (Fichiers)", data / "kio" / "servicemenus" / "goomini-servicemenu.desktop", False),
            ("Menu Dolphin (Dossiers)", data / "kio" / "servicemenus" / "goomini-project-servicemenu.desktop", False),
            ("Plasmoid Goomini Quota", data / "plasma" / "plasmoids" / "org.goomini.quota" / "metadata.json", False),
        ])
    elif env_desktop == "gnome":
        nautilus_dir = data / "nautilus" / "scripts" / "Goomini"
        for name in NAUTILUS_SCRIPTS:
            checks.append((f"Script Nautilus ({name})", nautilus_dir / name, True))

    missing: list[str] = []
    stale_launcher = False
    for label, path, must_exec in checks:
        if path.is_symlink() and not path.exists():
            missing.append(label)
            if must_exec:
                stale_launcher = True
            continue
        if not path.exists():
            missing.append(label)
            continue
        if must_exec and not os.access(path, os.X_OK):
            missing.append(label)
        # Also detect a launcher pointing into a temporary AppImage mount dir
        if must_exec and path.is_symlink():
            target = str(os.readlink(path))
            if "/tmp/.mount_" in target:
                missing.append(label)
                stale_launcher = True

    mode, target_path = resolve_launcher_target()
    return {
        "installed": len(missing) == 0,
        "missing": missing,
        "staleLauncher": stale_launcher,
        "mode": mode,
        "target": str(target_path),
        "desktop": env_desktop,
    }


def _make_executable(path: Path) -> None:
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def install_integrations(
    source_root: Path | None = None,
    *,
    data_home: Path | None = None,
    config_home: Path | None = None,
    bin_dir: Path | None = None,
    run_system_tools: bool = True,
    desktop: str | None = None,
) -> tuple[bool, str]:
    """Install user-local desktop integrations for KDE Plasma 6 and GNOME/other (repo & AppImage)."""
    root = source_root or project_root()
    data = data_home or xdg_data_home()
    cfg = config_home or xdg_config_home()
    bdir = bin_dir or _bin_dir()
    env_desktop = desktop or detect_desktop_environment()
    is_kde = env_desktop == "kde"

    integ = root / "integrations"
    if not integ.exists():
        return False, f"Dossier d'intégrations introuvable : {integ}"

    log: list[str] = []
    try:
        # Create target dirs (skip KDE-specific dirs on GNOME / other desktops)
        dirs = [
            bdir,
            data / "applications",
            data / "icons" / "hicolor" / "scalable" / "apps",
            cfg / "systemd" / "user",
        ]
        if is_kde:
            dirs.extend([
                data / "krunner" / "dbusplugins",
                data / "kio" / "servicemenus",
            ])
        elif env_desktop == "gnome":
            dirs.append(data / "nautilus" / "scripts" / "Goomini")
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)

        # 1. Launcher symlink / binary
        mode, target = resolve_launcher_target(root)
        launcher = bdir / "goomini"
        if not target.exists():
            return False, f"Cible du lanceur introuvable : {target}"
        if launcher.exists() or launcher.is_symlink():
            launcher.unlink()
        if mode == "repo":
            _make_executable(target)
        launcher.symlink_to(target)
        log.append(f"Lanceur lié ({mode}) : {launcher} -> {target}")

        # 2. Icon
        shutil.copy2(
            integ / "icons" / "org.goomini.svg",
            data / "icons" / "hicolor" / "scalable" / "apps" / "org.goomini.svg",
        )

        # 3. Desktop entries (main + HUD + HUD new + Quick Write dictation)
        for name in (
            "org.goomini.desktop",
            "org.goomini.hud.desktop",
            "org.goomini.hud-new.desktop",
            "org.goomini.dictate.desktop",
            "org.goomini.dictate-edit.desktop",
        ):
            shutil.copy2(integ / "desktop" / name, data / "applications" / name)

        # 4. systemd --user service
        shutil.copy2(integ / "systemd" / "goomini.service", cfg / "systemd" / "user" / "goomini.service")

        # 5-7. KDE Plasma 6 specific integrations (KRunner, Dolphin, Plasmoid)
        env = clean_subprocess_env()
        if is_kde:
            shutil.copy2(
                integ / "krunner" / "plasma-runner-goomini.desktop",
                data / "krunner" / "dbusplugins" / "plasma-runner-goomini.desktop",
            )
            for name in ("goomini-servicemenu.desktop", "goomini-project-servicemenu.desktop"):
                dst = data / "kio" / "servicemenus" / name
                shutil.copy2(integ / "dolphin" / name, dst)
                _make_executable(dst)

            plasmoid_src = integ / "plasmoid" / "org.goomini.quota"
            plasmoid_installed = False
            if run_system_tools and shutil.which("kpackagetool6"):
                check = subprocess.run(
                    ["kpackagetool6", "-t", "Plasma/Applet", "--show", "org.goomini.quota"],
                    capture_output=True,
                    text=True,
                    check=False,
                    env=env,
                )
                flag = "-u" if check.returncode == 0 else "-i"
                res = subprocess.run(
                    ["kpackagetool6", "-t", "Plasma/Applet", flag, str(plasmoid_src)],
                    capture_output=True,
                    text=True,
                    check=False,
                    env=env,
                )
                if res.returncode == 0:
                    plasmoid_installed = True
                    log.append("Plasmoid installé via kpackagetool6.")
            if not plasmoid_installed:
                dst_plasmoid = data / "plasma" / "plasmoids" / "org.goomini.quota"
                if dst_plasmoid.exists():
                    shutil.rmtree(dst_plasmoid)
                dst_plasmoid.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(plasmoid_src, dst_plasmoid)
                log.append("Plasmoid copié dans le dossier utilisateur.")
        elif env_desktop == "gnome":
            # Nautilus right-click scripts submenu (zero-dependency, works on immutable distros)
            nautilus_src = integ / "nautilus"
            nautilus_dst = data / "nautilus" / "scripts" / "Goomini"
            nautilus_dst.mkdir(parents=True, exist_ok=True)
            for name in NAUTILUS_SCRIPTS:
                src = nautilus_src / name
                dst = nautilus_dst / name
                shutil.copy2(src, dst)
                _make_executable(dst)
            log.append("Menus contextuels Nautilus installés.")
            if run_system_tools:
                kb_ok, kb_msg = register_gnome_keybindings(launcher, env=env)
                log.append(kb_msg if kb_ok else f"Raccourcis GNOME non enregistrés : {kb_msg}")

        # 8. Refresh desktop caches & systemd
        if run_system_tools:
            if shutil.which("systemctl"):
                subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True, check=False, env=env)
            if shutil.which("update-desktop-database"):
                subprocess.run(["update-desktop-database", str(data / "applications")], capture_output=True, check=False, env=env)
            if shutil.which("gtk-update-icon-cache"):
                subprocess.run(
                    ["gtk-update-icon-cache", "-f", "-t", str(data / "icons" / "hicolor")],
                    capture_output=True,
                    check=False,
                    env=env,
                )
            if is_kde and shutil.which("kbuildsycoca6"):
                subprocess.run(["kbuildsycoca6", "--noincremental"], capture_output=True, check=False, env=env)
            if is_kde and shutil.which("qdbus-qt6"):
                subprocess.run(
                    ["qdbus-qt6", "org.kde.KRunner", "/App", "org.kde.krunner.App.reloadConfiguration"],
                    capture_output=True,
                    check=False,
                    env=env,
                )

        status = check_integrations_status(data_home=data, config_home=cfg, bin_dir=bdir, desktop=env_desktop)
        if status["installed"]:
            label = "KDE Plasma" if is_kde else ("GNOME" if env_desktop == "gnome" else "bureau")
            log.append(f"Intégration {label} complète !")
            return True, "\n".join(log)
        return False, "Éléments encore manquants : " + ", ".join(status["missing"])
    except OSError as exc:
        return False, str(exc)
