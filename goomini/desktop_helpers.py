"""KDE/Wayland desktop helpers: clipboard, Spectacle screenshots, PipeWire audio, notifications, attachments."""

from __future__ import annotations

import base64
import mimetypes
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable

from .config import clean_subprocess_env, detect_desktop_environment


TEXT_MAX_BYTES = 256 * 1024
IMAGE_MIME_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}
AUDIO_MIME_TYPES = {"audio/wav", "audio/x-wav", "audio/mpeg", "audio/ogg", "audio/flac", "audio/webm"}

_notification_dispatcher: Callable[..., bool] | None = None


def set_notification_dispatcher(dispatcher: Callable[..., bool] | None) -> None:
    """Register the D-Bus notification dispatcher so clicked notifications reopen Goomini."""
    global _notification_dispatcher
    _notification_dispatcher = dispatcher


def command_exists(name: str) -> bool:
    return shutil.which(name) is not None


def notify(
    title: str,
    body: str,
    *,
    icon: str = "org.goomini",
    urgency: str = "normal",
    timeout_ms: int = 5000,
    on_click: Callable[[], None] | None = None,
) -> None:
    """Send a desktop notification (clickable via Freedesktop D-Bus when available, else notify-send)."""
    dispatcher = _notification_dispatcher
    if dispatcher is not None:
        try:
            if dispatcher(
                title,
                body,
                icon=icon,
                urgency=urgency,
                timeout_ms=timeout_ms,
                on_click=on_click,
            ):
                return
        except Exception:
            pass
    if not command_exists("notify-send"):
        return
    try:
        subprocess.Popen(
            [
                "notify-send",
                "--app-name=Goomini",
                f"--icon={icon}",
                f"--urgency={urgency}",
                f"--expire-time={timeout_ms}",
                title,
                body,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=clean_subprocess_env(),
        )
    except OSError:
        pass


def copy_to_clipboard(text: str) -> bool:
    if command_exists("wl-copy"):
        try:
            proc = subprocess.run(
                ["wl-copy"],
                input=text,
                text=True,
                timeout=5,
                check=False,
                env=clean_subprocess_env(),
            )
            return proc.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False
    return False


def read_clipboard_image() -> dict[str, Any] | None:
    """Read an image from the Wayland clipboard via wl-paste, or return None."""
    if not command_exists("wl-paste"):
        return None
    env = clean_subprocess_env()
    try:
        types_proc = subprocess.run(
            ["wl-paste", "--list-types"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
            env=env,
        )
        types = {line.strip() for line in types_proc.stdout.splitlines() if line.strip()}
    except (OSError, subprocess.TimeoutExpired):
        return None

    for img_mime in ("image/png", "image/jpeg", "image/webp"):
        if img_mime in types:
            try:
                proc = subprocess.run(
                    ["wl-paste", "--type", img_mime],
                    capture_output=True,
                    timeout=5,
                    check=False,
                    env=env,
                )
                if proc.returncode == 0 and proc.stdout:
                    ext = img_mime.split("/", 1)[1]
                    fd = tempfile.NamedTemporaryFile(prefix="goomini-clip-", suffix=f".{ext}", delete=False)
                    with fd:
                        fd.write(proc.stdout)
                    return {"kind": "image", "path": fd.name, "mime": img_mime, "size": len(proc.stdout)}
            except (OSError, subprocess.TimeoutExpired):
                pass
    return None


def read_clipboard() -> dict[str, Any]:
    """Read text or image from Wayland clipboard using wl-paste.

    Returns {'kind': 'image', 'path': str, 'mime': 'image/png'}
         or {'kind': 'text', 'text': str}
         or {'kind': 'empty'}.
    """
    if not command_exists("wl-paste"):
        return {"kind": "empty", "error": "wl-paste not installed"}
    env = clean_subprocess_env()
    try:
        types_proc = subprocess.run(
            ["wl-paste", "--list-types"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
            env=env,
        )
        types = {line.strip() for line in types_proc.stdout.splitlines() if line.strip()}
    except (OSError, subprocess.TimeoutExpired):
        types = set()

    for img_mime in ("image/png", "image/jpeg", "image/webp"):
        if img_mime in types:
            try:
                proc = subprocess.run(
                    ["wl-paste", "--type", img_mime],
                    capture_output=True,
                    timeout=5,
                    check=False,
                    env=env,
                )
                if proc.returncode == 0 and proc.stdout:
                    ext = img_mime.split("/", 1)[1]
                    fd = tempfile.NamedTemporaryFile(prefix="goomini-clip-", suffix=f".{ext}", delete=False)
                    with fd:
                        fd.write(proc.stdout)
                    return {"kind": "image", "path": fd.name, "mime": img_mime, "size": len(proc.stdout)}
            except (OSError, subprocess.TimeoutExpired):
                pass

    try:
        proc = subprocess.run(
            ["wl-paste", "--no-newline"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
            env=env,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return {"kind": "text", "text": proc.stdout}
    except (OSError, subprocess.TimeoutExpired):
        pass

    return {"kind": "empty"}


def _capture_screenshot_spectacle(mode: str = "region") -> tuple[str | None, str]:
    flag = {"region": "-r", "active": "-a", "full": "-f"}.get(mode, "-r")
    fd = tempfile.NamedTemporaryFile(prefix="goomini-shot-", suffix=".png", delete=False)
    out_path = Path(fd.name)
    fd.close()
    # Unlink before calling Spectacle and use `-i` (--new-instance) so KDE Spectacle 6.x
    # runs as an isolated blocking instance and writes the PNG reliably without D-Bus
    # early-return or pre-existing 0-byte file issues.
    out_path.unlink(missing_ok=True)
    try:
        proc = subprocess.run(
            ["spectacle", "-i", "-b", "-n", flag, "-o", str(out_path)],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
            env=clean_subprocess_env(),
        )
        if proc.returncode != 0 or not out_path.exists() or out_path.stat().st_size == 0:
            out_path.unlink(missing_ok=True)
            err_line = (proc.stderr or "").strip().splitlines()
            if proc.returncode != 0 and err_line:
                return None, f"Capture échouée : {err_line[-1][:140]}"
            return None, "Capture annulée"
        return str(out_path), ""
    except subprocess.TimeoutExpired:
        out_path.unlink(missing_ok=True)
        return None, "Délai de capture dépassé"
    except OSError as exc:
        out_path.unlink(missing_ok=True)
        return None, str(exc)


def _capture_screenshot_gnome_cli(mode: str = "region") -> tuple[str | None, str]:
    args = ["gnome-screenshot"]
    if mode == "region":
        args.append("-a")
    elif mode == "active":
        args.append("-w")
    fd = tempfile.NamedTemporaryFile(prefix="goomini-shot-", suffix=".png", delete=False)
    out_path = Path(fd.name)
    fd.close()
    out_path.unlink(missing_ok=True)
    args.extend(["-f", str(out_path)])
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
            env=clean_subprocess_env(),
        )
        if proc.returncode != 0 or not out_path.exists() or out_path.stat().st_size == 0:
            out_path.unlink(missing_ok=True)
            return None, "Capture annulée"
        return str(out_path), ""
    except subprocess.TimeoutExpired:
        out_path.unlink(missing_ok=True)
        return None, "Délai de capture dépassé"
    except OSError as exc:
        out_path.unlink(missing_ok=True)
        return None, str(exc)


def _capture_screenshot_portal(mode: str = "region", timeout: float = 120.0) -> tuple[str | None, str]:
    """Capture a screenshot via org.freedesktop.portal.Screenshot (GNOME Wayland / cross-desktop)."""
    import os
    import threading
    import urllib.parse

    try:
        import dbus
        import dbus.mainloop.glib
        from gi.repository import GLib
    except Exception:
        return None, "Aucun outil de capture disponible (spectacle / gnome-screenshot / portal)"

    done = threading.Event()
    outcome: dict[str, Any] = {"code": 1, "uri": ""}
    loop = None
    bus = None

    try:
        ml = dbus.mainloop.glib.DBusGMainLoop()
        bus = dbus.SessionBus(private=True, mainloop=ml)
        if not bus.name_has_owner("org.freedesktop.portal.Desktop"):
            return None, "Portail XDG indisponible pour la capture d'écran"

        sender = bus.get_unique_name().lstrip(":").replace(".", "_")
        token = f"goomini_shot_{os.getpid()}_{id(done)}"
        req_path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"

        def _on_response(response_code: int, results: dict[str, Any]) -> None:
            outcome["code"] = int(response_code)
            outcome["uri"] = str(results.get("uri", ""))
            done.set()
            if loop is not None:
                loop.quit()

        bus.add_signal_receiver(
            _on_response,
            signal_name="Response",
            dbus_interface="org.freedesktop.portal.Request",
            path=req_path,
        )

        default_ctx = GLib.MainContext.default()
        acquired = default_ctx.acquire()
        t = None
        if acquired:
            default_ctx.release()
            loop = GLib.MainLoop()
            t = threading.Thread(target=loop.run, daemon=True, name="goomini-portal-shot")
            t.start()

        portal = bus.get_object("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop")
        iface = dbus.Interface(portal, "org.freedesktop.portal.Screenshot")
        iface.Screenshot(
            "",
            {
                "handle_token": token,
                "interactive": dbus.Boolean(mode in ("region", "active")),
            },
        )
        if not done.wait(timeout=timeout):
            if loop is not None:
                loop.quit()
            return None, "Délai de capture dépassé"
        if loop is not None:
            loop.quit()
        if t is not None:
            t.join(timeout=0.3)

        if outcome["code"] != 0 or not outcome["uri"]:
            return None, "Capture annulée"

        parsed = urllib.parse.urlparse(outcome["uri"])
        if parsed.scheme != "file":
            return None, f"URI de capture non gérée : {outcome['uri']}"
        src = Path(urllib.parse.unquote(parsed.path))
        if not src.is_file() or src.stat().st_size == 0:
            return None, "Fichier de capture introuvable"
        fd = tempfile.NamedTemporaryFile(prefix="goomini-shot-", suffix=src.suffix or ".png", delete=False)
        dst = Path(fd.name)
        fd.close()
        shutil.copy2(src, dst)
        return str(dst), ""
    except Exception as exc:
        return None, f"Capture échouée : {exc}"
    finally:
        if loop is not None:
            try:
                loop.quit()
            except Exception:
                pass
        if bus is not None:
            try:
                bus.close()
            except Exception:
                pass


def capture_screenshot(mode: str = "region") -> tuple[str | None, str]:
    """Capture a screenshot across KDE (Spectacle) and GNOME/Wayland (gnome-screenshot / XDG Portal).

    mode: 'region' | 'active' | 'full'
    Returns (path_or_none, error_message).
    """
    desktop = detect_desktop_environment()
    if desktop == "kde" and command_exists("spectacle"):
        return _capture_screenshot_spectacle(mode)
    if command_exists("gnome-screenshot"):
        return _capture_screenshot_gnome_cli(mode)
    path, err = _capture_screenshot_portal(mode)
    if path is not None or err == "Capture annulée":
        return path, err
    if command_exists("spectacle"):
        return _capture_screenshot_spectacle(mode)
    return None, err


class VoiceRecorder:
    """PipeWire audio recorder using `pw-record` (fallback `parecord`/`arecord`)."""

    def __init__(self, sample_rate: int = 16000) -> None:
        self.sample_rate = sample_rate
        self._proc: subprocess.Popen[bytes] | None = None
        self._output_path: Path | None = None

    @property
    def is_recording(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def available_backend(self) -> str | None:
        for tool in ("pw-record", "parecord", "arecord"):
            if command_exists(tool):
                return tool
        return None

    def start(self) -> tuple[bool, str]:
        if self.is_recording:
            return True, ""
        backend = self.available_backend()
        if not backend:
            return False, "Aucun outil d'enregistrement audio trouvé (pw-record/parecord/arecord)"
        fd = tempfile.NamedTemporaryFile(prefix="goomini-voice-", suffix=".wav", delete=False)
        self._output_path = Path(fd.name)
        fd.close()
        if backend == "pw-record":
            cmd = [backend, "--rate", str(self.sample_rate), "--channels", "1", "--format", "s16", str(self._output_path)]
        elif backend == "parecord":
            cmd = [backend, "--rate", str(self.sample_rate), "--channels", "1", "--file-format=wav", str(self._output_path)]
        else:
            cmd = [backend, "-r", str(self.sample_rate), "-c", "1", "-f", "S16_LE", "-t", "wav", str(self._output_path)]
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=clean_subprocess_env(),
            )
            return True, ""
        except OSError as exc:
            self._output_path.unlink(missing_ok=True)
            self._output_path = None
            return False, str(exc)

    def stop(self) -> str | None:
        proc = self._proc
        path = self._output_path
        self._proc = None
        self._output_path = None
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                proc.kill()
        if path and path.exists() and path.stat().st_size > 44:
            return str(path)
        if path:
            path.unlink(missing_ok=True)
        return None

    def cancel(self) -> None:
        path = self.stop()
        if path:
            Path(path).unlink(missing_ok=True)


def guess_mime(path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(path))
    if mime:
        return mime
    suffix = path.suffix.lower()
    if suffix in {".md", ".py", ".qml", ".js", ".ts", ".json", ".yaml", ".yml", ".toml", ".sh", ".css", ".html", ".rs", ".go", ".c", ".cpp", ".h", ".txt", ".log", ".ini", ".cfg", ".desktop", ".service"}:
        return "text/plain"
    if suffix == ".wav":
        return "audio/wav"
    return "application/octet-stream"


def encode_file_to_acp_block(path_str: str) -> dict[str, Any]:
    """Convert a local file path to an ACP `session/prompt` ContentBlock."""
    path = Path(path_str).expanduser()
    if not path.exists():
        return {"type": "text", "text": f"[Fichier introuvable: {path}]"}
    if path.is_dir():
        return {"type": "text", "text": f"[Dossier référencé: {path}]"}

    mime = guess_mime(path)
    if mime in IMAGE_MIME_TYPES:
        raw = path.read_bytes()
        return {
            "type": "image",
            "data": base64.b64encode(raw).decode("ascii"),
            "mimeType": mime,
        }
    if mime in AUDIO_MIME_TYPES:
        raw = path.read_bytes()
        return {
            "type": "audio",
            "data": base64.b64encode(raw).decode("ascii"),
            "mimeType": "audio/wav" if mime == "audio/x-wav" else mime,
        }

    # Text / source file -> embeddedContext resource
    uri = path.resolve().as_uri()
    try:
        raw = path.read_bytes()
        if len(raw) <= TEXT_MAX_BYTES and b"\x00" not in raw[:4096]:
            text = raw.decode("utf-8", errors="replace")
            return {
                "type": "resource",
                "resource": {
                    "uri": uri,
                    "mimeType": mime if mime.startswith("text/") else "text/plain",
                    "text": text,
                },
            }
    except OSError:
        pass
    return {"type": "resource_link", "uri": uri, "name": path.name, "mimeType": mime}
