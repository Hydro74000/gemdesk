"""Key-based internationalization (i18n) loader with system locale detection and safe fallback."""

from __future__ import annotations

import json
import locale
import os
import re
from pathlib import Path
from typing import Any

from ..config import project_root

SUPPORTED_LANGUAGES: tuple[str, ...] = ("fr", "en", "de", "nl", "es", "pt", "ja", "zh-TW")

LANGUAGE_NATIVE_NAMES: dict[str, str] = {
    "fr": "Français",
    "en": "English",
    "de": "Deutsch",
    "nl": "Nederlands",
    "es": "Español",
    "pt": "Português",
    "ja": "日本語",
    "zh-TW": "繁體中文",
}

_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")


def i18n_dir() -> Path:
    return project_root() / "goomini" / "i18n"


def normalize_language_code(raw: str | None) -> str | None:
    """Map a POSIX/BCP-47 locale tag to one of SUPPORTED_LANGUAGES, or None if unsupported."""
    if not raw:
        return None
    token = raw.strip().split(":", 1)[0].split(".", 1)[0].split("@", 1)[0]
    if not token or token.upper() in ("C", "POSIX"):
        return None
    norm = token.replace("_", "-").lower()

    if norm in ("zh-tw", "zh-hk", "zh-mo") or norm.startswith("zh-hant"):
        return "zh-TW"
    if norm.startswith("zh"):
        # This app ships Traditional Chinese (zh-TW) specifically.
        return "zh-TW"

    base = norm.split("-", 1)[0]
    if base in ("fr", "en", "de", "nl", "es", "pt", "ja"):
        return base
    return None


def detect_system_language() -> str:
    """Detect preferred supported language from environment / system locale (fallback: 'en')."""
    for env_key in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
        val = os.environ.get(env_key, "")
        if env_key == "LANGUAGE" and ":" in val:
            for part in val.split(":"):
                code = normalize_language_code(part)
                if code:
                    return code
        else:
            code = normalize_language_code(val)
            if code:
                return code
    try:
        loc, _enc = locale.getlocale()
        code = normalize_language_code(loc)
        if code:
            return code
    except Exception:
        pass
    return "en"


def validate_language_setting(raw: str | None) -> str:
    """Return 'auto' or a valid supported language code."""
    if not raw:
        return "auto"
    val = str(raw).strip()
    if val.lower() == "auto":
        return "auto"
    if val in SUPPORTED_LANGUAGES:
        return val
    return normalize_language_code(val) or "auto"


def load_catalog(code: str, *, base_dir: Path | None = None) -> dict[str, str]:
    """Load flat string entries from `<code >.json` (excluding `_meta`)."""
    root = base_dir or i18n_dir()
    path = root / f"{code}.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items() if k != "_meta" and isinstance(v, str)}


def extract_placeholders(text: str) -> set[str]:
    return set(_PLACEHOLDER_RE.findall(text))


def format_string(template: str, params: dict[str, Any] | None = None) -> str:
    if not params:
        return template

    def _repl(match: re.Match[str]) -> str:
        key = match.group(1)
        return str(params[key]) if key in params else match.group(0)

    return _PLACEHOLDER_RE.sub(_repl, template)


class I18n:
    """Stateful translation provider with fallback chain: active -> en -> fr -> key."""

    def __init__(self, configured_language: str = "auto", *, base_dir: Path | None = None) -> None:
        self._base_dir = base_dir
        self._configured = validate_language_setting(configured_language)
        self._effective = detect_system_language() if self._configured == "auto" else self._configured
        self._fallback_fr = load_catalog("fr", base_dir=base_dir)
        self._fallback_en = load_catalog("en", base_dir=base_dir)
        self._cache: dict[str, dict[str, str]] = {"fr": self._fallback_fr, "en": self._fallback_en}
        self._active_map: dict[str, str] = {}
        self._rebuild_active_map()

    @property
    def configured_language(self) -> str:
        return self._configured

    @property
    def effective_language(self) -> str:
        return self._effective

    def set_language(self, configured_language: str) -> bool:
        new_cfg = validate_language_setting(configured_language)
        new_eff = detect_system_language() if new_cfg == "auto" else new_cfg
        changed = (new_cfg != self._configured) or (new_eff != self._effective)
        self._configured = new_cfg
        self._effective = new_eff
        if changed:
            self._rebuild_active_map()
        return changed

    def _rebuild_active_map(self) -> None:
        if self._effective not in self._cache:
            self._cache[self._effective] = load_catalog(self._effective, base_dir=self._base_dir)
        merged = dict(self._fallback_fr)
        merged.update(self._fallback_en)
        merged.update(self._cache.get(self._effective) or {})
        self._active_map = merged

    def catalog_map(self) -> dict[str, str]:
        """Return a flat copy of the active merged catalog (for reactive QML bindings)."""
        return dict(self._active_map)

    def language_options(self) -> list[dict[str, str]]:
        sys_code = detect_system_language()
        sys_name = LANGUAGE_NATIVE_NAMES.get(sys_code, sys_code)
        auto_label = self.tr("settings.language_auto", lang=sys_name)
        opts = [{"code": "auto", "label": auto_label}]
        for code in SUPPORTED_LANGUAGES:
            opts.append({"code": code, "label": LANGUAGE_NATIVE_NAMES[code]})
        return opts

    def tr(self, key: str, **params: Any) -> str:
        template = self._active_map.get(key, key)
        return format_string(template, params) if params else template
