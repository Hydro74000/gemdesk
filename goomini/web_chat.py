"""Helpers for the Gemini Web (PWA/browser) Chat mode and Task <-> Web context briefs."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any

from .config import clean_subprocess_env

GEMINI_WEB_URL = "https://gemini.google.com/app"

_KWIN_FOCUS_JS_TEMPLATE = r'''
(function() {
    const list = workspace.windowList();
    let best = null;
    for (const w of list) {
        const rc = (w.resourceClass || "").toString().toLowerCase();
        const rn = (w.resourceName || "").toString().toLowerCase();
        const cap = (w.caption || "").toString().toLowerCase();
        const isGoomini = rc.includes("goomini") || rn.includes("goomini");
        if (isGoomini) continue;
        const isGeminiClass = rc.includes("gemini.google.com") || rc.includes("chrome-gemini");
        const isBrowser = rc.includes("chrome") || rc.includes("chromium") || rc.includes("brave")
            || rc.includes("edge") || rc.includes("vivaldi") || rc.includes("firefox") || rn.includes("chrome");
        const isGeminiCap = /\bgemini\b/.test(cap) && !cap.includes("goomini");
        if (isGeminiClass) {
            best = w;
            break;
        }
        if (isBrowser && isGeminiCap && best === null) {
            best = w;
        }
    }
    if (best !== null) {
        try { best.minimized = false; } catch (e) {}
        try {
            if (best.desktops && best.desktops.length > 0 && workspace.currentDesktop
                && best.desktops.indexOf(workspace.currentDesktop) === -1) {
                workspace.currentDesktop = best.desktops[0];
            }
        } catch (e) {}
        try { workspace.activeWindow = best; } catch (e) {}
        callDBus("__BUS_NAME__", "/Focus", "__IFACE__", "Report", "1");
    } else {
        callDBus("__BUS_NAME__", "/Focus", "__IFACE__", "Report", "0");
    }
})();
'''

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
    """Build a short, editable Markdown brief from a Goomini Task for Gemini Web.

    Excludes tool calls, raw command outputs, thoughts, attachments, and memory files.
    """
    title = " ".join((session_title or "Task Goomini").split()).strip()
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

    header = f"# Contexte depuis Goomini Task — {title}\n"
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
            if "goomini" not in desktop.name.lower():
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


_focus_seq = 0
_focus_lock = threading.Lock()


def focus_gemini_web_window(timeout: float = 0.8) -> bool:
    """Ask KWin 6 (Wayland) via D-Bus scripting to focus an existing Gemini Web window.

    Returns True if a matching window was found and activated, False otherwise.
    Uses a private GLib MainContext so it never interferes with Qt or GoominiDBusHost.
    """
    global _focus_seq
    try:
        import os

        import dbus
        import dbus.mainloop.glib
        import dbus.service
        from gi.repository import GLib
    except Exception:
        return False

    with _focus_lock:
        _focus_seq += 1
        seq = _focus_seq
    pid = os.getpid()
    bus_name_str = f"org.goomini.WinFocus_{pid}_{seq}"
    iface_str = "org.goomini.WinFocus"
    script_name = f"goomini_focus_gemini_{pid}_{seq}"

    done = threading.Event()
    result = [False]
    script_path = ""
    loop = None
    bus = None
    bus_name_obj = None
    scripting_iface = None

    try:
        ml = dbus.mainloop.glib.DBusGMainLoop()
        bus = dbus.SessionBus(private=True, mainloop=ml)
        if not bus.name_has_owner("org.kde.KWin"):
            return False

        class _FocusCallback(dbus.service.Object):
            @dbus.service.method(iface_str, in_signature="s", out_signature="")
            def Report(self, code: str) -> None:
                result[0] = (str(code) == "1")
                done.set()
                if loop is not None:
                    loop.quit()

        bus_name_obj = dbus.service.BusName(bus_name_str, bus)
        _cb = _FocusCallback(bus, "/Focus")  # noqa: F841

        js = (
            _KWIN_FOCUS_JS_TEMPLATE
            .replace("__BUS_NAME__", bus_name_str)
            .replace("__IFACE__", iface_str)
        )
        fd = tempfile.NamedTemporaryFile(prefix="goomini-kwin-focus-", suffix=".js", delete=False, mode="w", encoding="utf-8")
        script_path = fd.name
        with fd:
            fd.write(js)

        scripting_obj = bus.get_object("org.kde.KWin", "/Scripting")
        scripting_iface = dbus.Interface(scripting_obj, "org.kde.kwin.Scripting")
        scripting_iface.unloadScript(script_name, signature="s")
        sid = scripting_iface.loadScript(script_path, script_name, signature="ss")
        if int(sid) < 0:
            return False

        # If a GLib main loop is already running (e.g. GoominiDBusHost), it dispatches
        # our callback automatically; otherwise run a temporary loop for the probe.
        default_ctx = GLib.MainContext.default()
        acquired = default_ctx.acquire()
        t = None
        if acquired:
            default_ctx.release()
            loop = GLib.MainLoop()

            def _run_loop() -> None:
                if loop is not None:
                    loop.run()

            t = threading.Thread(target=_run_loop, daemon=True, name="goomini-kwin-focus")
            t.start()

        scripting_iface.start()
        done.wait(timeout=timeout)
        if loop is not None:
            loop.quit()
        if t is not None:
            t.join(timeout=0.3)
        return result[0]
    except Exception:
        return False
    finally:
        if scripting_iface is not None:
            try:
                scripting_iface.unloadScript(script_name, signature="s")
            except Exception:
                pass
        if loop is not None:
            try:
                loop.quit()
            except Exception:
                pass
        if bus_name_obj is not None:
            try:
                del bus_name_obj
            except Exception:
                pass
        if bus is not None:
            try:
                bus.close()
            except Exception:
                pass
        if script_path:
            Path(script_path).unlink(missing_ok=True)


def _focus_gemini_via_gnome_or_wmctrl() -> bool:
    """Fallback focus helpers for GNOME (Window Calls extension) and X11/XWayland (wmctrl)."""
    # 1. Optional GNOME Shell Window Calls extension (org.gnome.Shell.Extensions.Windows)
    try:
        import json

        import dbus

        bus = dbus.SessionBus()
        if bus.name_has_owner("org.gnome.Shell"):
            obj = bus.get_object("org.gnome.Shell", "/org/gnome/Shell/Extensions/Windows")
            iface = dbus.Interface(obj, "org.gnome.Shell.Extensions.Windows")
            raw_list = str(iface.List())
            windows = json.loads(raw_list)
            for w in windows:
                wm_class = str(w.get("wm_class") or "").lower()
                title = str(w.get("title") or "").lower()
                if "goomini" in wm_class or "goomini" in title:
                    continue
                is_gemini_class = "gemini.google.com" in wm_class or "chrome-gemini" in wm_class
                is_browser = any(b in wm_class for b in ("chrome", "chromium", "brave", "edge", "vivaldi", "firefox"))
                if is_gemini_class or (is_browser and re.search(r"\bgemini\b", title)):
                    iface.Activate(dbus.UInt32(int(w["id"])))
                    return True
    except Exception:
        pass

    # 2. X11 / XWayland fallback via wmctrl (safe no-op if window isn't exposed to XWayland)
    if shutil.which("wmctrl"):
        try:
            proc = subprocess.run(
                ["wmctrl", "-lx"],
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
                env=clean_subprocess_env(),
            )
            if proc.returncode == 0:
                for line in proc.stdout.splitlines():
                    low = line.lower()
                    if "goomini" in low:
                        continue
                    is_gemini_class = "gemini.google.com" in low or "chrome-gemini" in low
                    is_browser = any(b in low for b in ("chrome", "chromium", "brave", "edge", "vivaldi", "firefox"))
                    if is_gemini_class or (is_browser and re.search(r"\bgemini\b", low)):
                        win_id = line.split()[0]
                        act = subprocess.run(
                            ["wmctrl", "-ia", win_id],
                            timeout=2,
                            check=False,
                            env=clean_subprocess_env(),
                        )
                        if act.returncode == 0:
                            return True
        except Exception:
            pass
    return False


def open_gemini_web(url: str = GEMINI_WEB_URL, *, focus_existing: bool = True) -> tuple[bool, str]:
    """Focus an existing Gemini Web window if open, otherwise launch a single PWA/app window."""
    if focus_existing and (focus_gemini_web_window() or _focus_gemini_via_gnome_or_wmctrl()):
        return True, "focused-existing"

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
