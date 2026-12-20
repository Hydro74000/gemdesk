"""Helpers for the Gemini Web (PWA/browser) Chat mode and Task <-> Web context briefs."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .config import clean_subprocess_env

GEMINI_WEB_URL = "https://gemini.google.com/app"

_NATIVE_CHROMIUM_BINS = (
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "brave-browser",
    "brave",
    "microsoft-edge",
    "vivaldi",
)

_FLATPAK_CHROMIUM_IDS = (
    "com.google.Chrome",
    "org.chromium.Chromium",
    "com.brave.Browser",
    "com.microsoft.Edge",
    "com.vivaldi.Vivaldi",
)

# Redact obvious API keys, bearer tokens, and private key blocks before exporting to web chat.
_SECRET_PATTERNS = (
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----", re.DOTALL), "[CLÉ PRIVÉE MASQUÉE]"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{25,}\b"), "[CLÉ API MASQUÉE]"),
    (re.compile(r"\b(?:sk|ghp|gho|github_pat|xoxb|xoxp)[-_][0-9A-Za-z_\-]{16,}\b"), "[TOKEN MASQUÉ]"),
    (re.compile(r"(?i)\b(Bearer\s+)[0-9A-Za-z._\-+/=]{16,}"), r"\1[TOKEN MASQUÉ]"),
)


def redact_obvious_secrets(text: str) -> str:
    out = text
    for pattern, repl in _SECRET_PATTERNS:
        out = pattern.sub(repl, out)
    return out


def build_task_to_web_brief(
    session_title: str,
    messages: list[dict[str, Any]],
    *,
    max_messages: int = 8,
    max_chars: int = 6000,
) -> str:
    """Build a short, editable Markdown brief from a Gemdesk Task for Gemini Web.

    Excludes tool calls, raw command outputs, thoughts, attachments, and memory files.
    """
    title = " ".join((session_title or "Task Gemdesk").split()).strip()
    exchanges: list[str] = []
    for msg in messages:
        role = str(msg.get("role") or "")
        if role not in ("user", "assistant"):
            continue
        raw = str(msg.get("rawText") or "").strip()
        if not raw:
            continue
        cleaned = redact_obvious_secrets(raw)
        if len(cleaned) > 1600:
            cleaned = cleaned[:1600].rstrip() + "\n[…]"
        label = "Moi" if role == "user" else "Gemini Task"
        exchanges.append(f"**{label} :**\n{cleaned}")

    if max_messages > 0 and len(exchanges) > max_messages:
        exchanges = exchanges[-max_messages:]

    header = f"# Contexte depuis Gemdesk Task — {title}\n"
    footer = "\n\n## Question / Prochaine action\n"
    if not exchanges:
        return header + "\n(Aucun message dans cette tâche pour l'instant.)" + footer

    body_lines: list[str] = []
    used = len(header) + len(footer) + 32
    for block in reversed(exchanges):
        if body_lines and used + len(block) + 2 > max_chars:
            body_lines.append("*(Messages antérieurs omis pour rester concis.)*")
            break
        body_lines.append(block)
        used += len(block) + 2
    body_lines.reverse()

    return header + "\n## Derniers échanges\n\n" + "\n\n".join(body_lines) + footer


def wrap_web_to_task_context(raw_text: str, *, max_chars: int = 12000) -> str:
    """Format text copied from Gemini Web as an external reference quote for a Task draft."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return ""
    if len(text) > max_chars:
        text = text[:max_chars].rstrip() + "\n[… tronqué]"
    quoted = "\n".join(f"> {ln}" if ln else ">" for ln in text.split("\n"))
    return (
        "## Contexte importé depuis Gemini Web (référence externe à vérifier)\n"
        f"{quoted}\n\n"
        "Demande : "
    )


def _installed_flatpak_apps() -> set[str]:
    if not shutil.which("flatpak"):
        return set()
    try:
        proc = subprocess.run(
            ["flatpak", "list", "--app", "--columns=application"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
            env=clean_subprocess_env(),
        )
        if proc.returncode == 0:
            return {ln.strip() for ln in proc.stdout.splitlines() if ln.strip()}
    except (OSError, subprocess.TimeoutExpired):
        pass
    return set()


def _find_gemini_pwa_desktop(apps_dir: Path | None = None) -> str | None:
    """Check if the user already installed Gemini Web as a standalone desktop app."""
    base = apps_dir or (Path.home() / ".local" / "share" / "applications")
    if not base.is_dir():
        return None
    for desktop in sorted(base.glob("*.desktop")):
        try:
            content = desktop.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        low = content.lower()
        if "gemini" in low and ("gemini.google.com" in low or "name=gemini" in low):
            if "gemdesk" not in desktop.name.lower():
                return desktop.stem
    return None


def find_gemini_web_launcher(
    url: str = GEMINI_WEB_URL,
    *,
    flatpak_apps: set[str] | None = None,
    apps_dir: Path | None = None,
) -> list[str]:
    """Return the best command to open Gemini Web as a dedicated app window (or browser fallback)."""
    pwa_id = _find_gemini_pwa_desktop(apps_dir=apps_dir)
    if pwa_id and shutil.which("gtk-launch"):
        return ["gtk-launch", pwa_id]

    for binary in _NATIVE_CHROMIUM_BINS:
        found = shutil.which(binary)
        if found:
            return [found, f"--app={url}"]

    installed = flatpak_apps if flatpak_apps is not None else _installed_flatpak_apps()
    for app_id in _FLATPAK_CHROMIUM_IDS:
        if app_id in installed:
            return ["flatpak", "run", app_id, f"--app={url}"]

    if shutil.which("xdg-open"):
        return ["xdg-open", url]
    return []


def open_gemini_web(url: str = GEMINI_WEB_URL) -> tuple[bool, str]:
    """Launch Gemini Web in a standalone PWA/app window (detached, clean env)."""
    cmd = find_gemini_web_launcher(url)
    if not cmd:
        return False, "Aucun navigateur ou xdg-open trouvé."
    try:
        subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env=clean_subprocess_env(),
        )
        return True, " ".join(cmd[:3])
    except OSError as exc:
        return False, str(exc)
