"""Configuration management, XDG paths, and KDE color-scheme integration."""

from __future__ import annotations

import configparser
import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


def xdg_config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))


def xdg_data_home() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local/share"))


def xdg_cache_home() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache"))


def config_dir() -> Path:
    return xdg_config_home() / "goomini"


def settings_path() -> Path:
    return config_dir() / "settings.json"


def cache_dir() -> Path:
    return xdg_cache_home() / "goomini"


def project_root() -> Path:
    import sys

    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent.parent


def clean_subprocess_env() -> dict[str, str]:
    """Return an environment stripped of PyInstaller's bundled Qt/library paths.

    Prevents child processes (`agy`, `git`, `spectacle`, `pw-record`, `wl-paste`)
    launched from the AppImage from loading mismatched bundled Qt 6.12 / libpcre2 libs.
    """
    env = os.environ.copy()
    orig = env.get("LD_LIBRARY_PATH_ORIG")
    if orig is not None:
        env["LD_LIBRARY_PATH"] = orig
    else:
        ld = env.get("LD_LIBRARY_PATH", "")
        if ld and ("_internal" in ld or "/tmp/.mount_" in ld):
            kept = [p for p in ld.split(":") if p and "_internal" not in p and "/tmp/.mount_" not in p]
            if kept:
                env["LD_LIBRARY_PATH"] = ":".join(kept)
            else:
                env.pop("LD_LIBRARY_PATH", None)
    for var in (
        "QT_PLUGIN_PATH",
        "QT_QPA_PLATFORM_PLUGIN_PATH",
        "QML_IMPORT_PATH",
        "QML2_IMPORT_PATH",
        "PYTHONHOME",
        "PYTHONPATH",
    ):
        val = env.get(var, "")
        if val and ("_internal" in val or "/tmp/.mount_" in val):
            kept = [p for p in val.split(":") if p and "_internal" not in p and "/tmp/.mount_" not in p]
            if kept:
                env[var] = ":".join(kept)
            else:
                env.pop(var, None)
    return env


@dataclass
class Settings:
    """User preferences stored in ~/.config/goomini/settings.json."""

    agy_binary: str = "agy"
    default_model: str = ""   # "" = use Google/agy server default (then remembers last used)
    default_effort: str = ""  # "" = use Google/agy server default (then remembers last used)
    default_mode: str = "auto"
    default_cwd: str = field(default_factory=lambda: str(Path.home()))
    sandbox: bool = False
    notifications: bool = True
    notify_on_permission: bool = True
    notify_on_finish: bool = True
    start_minimized: bool = False
    close_to_tray: bool = True
    usage_refresh_seconds: int = 120
    krunner_prefix: str = "gem"
    hud_shortcut_hint: str = "Meta+Shift+G"
    hud_new_shortcut_hint: str = "Meta+Ctrl+G"
    audio_sample_rate: int = 16000
    recent_projects: list[str] = field(default_factory=list)
    show_thinking_expanded: bool = False
    compact_tool_steps: bool = True
    sidebar_collapsed: bool = False
    font_size: int = 13
    install_prompt_dismissed: bool = False
    check_updates_enabled: bool = True
    update_channel: str = "auto"  # "auto" | "stable" | "unstable"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Settings":
        valid = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
        filtered = {k: v for k, v in data.items() if k in valid}
        if "recent_projects" in filtered and not isinstance(filtered["recent_projects"], list):
            filtered["recent_projects"] = []
        return cls(**filtered)


def _legacy_settings_path() -> Path:
    return xdg_config_home() / "gemdesk" / "settings.json"


def load_settings(path: Path | None = None) -> Settings:
    target = path or settings_path()
    source = target
    migrating = False
    if not target.exists() and path is None:
        legacy = _legacy_settings_path()
        if legacy.exists():
            source = legacy
            migrating = True
        else:
            return Settings()
    elif not target.exists():
        return Settings()

    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            settings = Settings.from_dict(raw)
            if migrating:
                save_settings(settings, target)
            return settings
    except (OSError, json.JSONDecodeError):
        pass
    return Settings()


def save_settings(settings: Settings, path: Path | None = None) -> None:
    target = path or settings_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(settings.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(target)


def add_recent_project(settings: Settings, directory: str, limit: int = 10) -> None:
    norm = str(Path(directory).expanduser().resolve())
    items = [p for p in settings.recent_projects if p != norm]
    items.insert(0, norm)
    settings.recent_projects = items[:limit]


def _rgb_to_hex(rgb_str: str | None, fallback: str) -> str:
    if not rgb_str:
        return fallback
    parts = [p.strip() for p in rgb_str.split(",")]
    if len(parts) < 3:
        return fallback
    try:
        r, g, b = (max(0, min(255, int(parts[i]))) for i in range(3))
        return f"#{r:02x}{g:02x}{b:02x}"
    except ValueError:
        return fallback


def _luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return 0.1
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def detect_desktop_environment() -> str:
    """Return normalized desktop environment: 'kde' | 'gnome' | 'other'."""
    raw = f"{os.environ.get('XDG_CURRENT_DESKTOP', '')} {os.environ.get('DESKTOP_SESSION', '')}".lower()
    if "kde" in raw or "plasma" in raw:
        return "kde"
    if "gnome" in raw or "ubuntu" in raw or "pop" in raw:
        return "gnome"
    return "other"


def detect_portal_prefers_dark() -> bool | None:
    """Query XDG Desktop Portal (then gsettings) for dark/light preference.

    Returns True (dark), False (light), or None (unknown).
    """
    try:
        import dbus

        bus = dbus.SessionBus()
        if bus.name_has_owner("org.freedesktop.portal.Desktop"):
            portal = bus.get_object("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop")
            val = portal.ReadOne(
                "org.freedesktop.appearance",
                "color-scheme",
                dbus_interface="org.freedesktop.portal.Settings",
            )
            code = int(val)
            if code == 1:
                return True
            if code == 2:
                return False
    except Exception:
        pass

    try:
        import shutil
        import subprocess

        if shutil.which("gsettings"):
            proc = subprocess.run(
                ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
                env=clean_subprocess_env(),
            )
            if proc.returncode == 0:
                out = proc.stdout.strip().lower()
                if "prefer-dark" in out:
                    return True
                if "prefer-light" in out or out == "'default'":
                    return False
    except Exception:
        pass
    return None


def load_kde_palette(kdeglobals_path: Path | None = None) -> dict[str, Any]:
    """Read KDE Plasma's kdeglobals (or XDG Portal / GNOME theme) and return a cohesive palette."""
    path = kdeglobals_path or (xdg_config_home() / "kdeglobals")
    has_kdeglobals = path.exists()
    cp = configparser.ConfigParser(interpolation=None)
    if has_kdeglobals:
        try:
            cp.read(path, encoding="utf-8")
        except configparser.Error:
            has_kdeglobals = False

    def get(section: str, key: str, fallback: str) -> str:
        if cp.has_section(section) and cp.has_option(section, key):
            return _rgb_to_hex(cp.get(section, key), fallback)
        return fallback

    if has_kdeglobals and cp.has_section("Colors:Window"):
        window_bg = get("Colors:Window", "BackgroundNormal", "#202329")
        is_dark = _luminance(window_bg) < 0.5
    else:
        portal_dark = detect_portal_prefers_dark()
        is_dark = True if portal_dark is None else portal_dark
        window_bg = "#11141a" if is_dark else "#f6f5f4"

    if is_dark:
        # Deep neutral dark hierarchy (GitHub/VS Code Dark inspired) so cards stay
        # calm and darker than inline code pills, avoiding washed-out slate grays
        # and stark black cutouts. Still inherits KDE accent & semantic colors.
        defaults = {
            "windowBg": "#11141a",
            "surface": "#0e1116",
            "surfaceAlt": "#1c212b",
            "sidebar": "#13171e",
            "card": "#161a22",
            "cardHover": "#212734",
            "border": "#2a313e",
            "text": "#e6edf3",
            "textMuted": "#9aa5b4",
            "accent": get("Colors:Window", "ForegroundActive", "#3daee9"),
            "accentHover": get("Colors:Window", "DecorationHover", "#55a1cd"),
            "accentSoft": "#1a2f45",
            "success": get("Colors:Window", "ForegroundPositive", "#27ae60"),
            "warning": get("Colors:Window", "ForegroundNeutral", "#f67400"),
            "danger": get("Colors:Window", "ForegroundNegative", "#da4453"),
            "userBubble": "#1b2e44",
            "codeBg": "#242a36",
        }
    else:
        defaults = {
            "windowBg": window_bg,
            "surface": get("Colors:View", "BackgroundNormal", "#fcfcfc"),
            "surfaceAlt": get("Colors:View", "BackgroundAlternate", "#eff0f1"),
            "sidebar": "#eef0f2",
            "card": "#ffffff",
            "cardHover": "#e8ecef",
            "border": "#cfd5db",
            "text": get("Colors:Window", "ForegroundNormal", "#232629"),
            "textMuted": get("Colors:Window", "ForegroundInactive", "#6c757d"),
            "accent": get("Colors:Window", "ForegroundActive", "#1d99f3"),
            "accentHover": get("Colors:Window", "DecorationHover", "#3daee9"),
            "accentSoft": "#d8eefb",
            "success": get("Colors:Window", "ForegroundPositive", "#27ae60"),
            "warning": get("Colors:Window", "ForegroundNeutral", "#f67400"),
            "danger": get("Colors:Window", "ForegroundNegative", "#da4453"),
            "userBubble": "#dceeff",
            "codeBg": "#f3f5f7",
        }
    defaults["isDark"] = is_dark
    return defaults
