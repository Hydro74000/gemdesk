"""KDE/Wayland desktop helpers: clipboard, Spectacle screenshots, PipeWire audio, notifications, attachments."""

from __future__ import annotations

import base64
import mimetypes
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .config import clean_subprocess_env


TEXT_MAX_BYTES = 256 * 1024
IMAGE_MIME_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}
AUDIO_MIME_TYPES = {"audio/wav", "audio/x-wav", "audio/mpeg", "audio/ogg", "audio/flac", "audio/webm"}


def command_exists(name: str) -> bool:
    return shutil.which(name) is not None


def notify(title: str, body: str, *, icon: str = "org.gemdesk", urgency: str = "normal", timeout_ms: int = 5000) -> None:
    """Send a desktop notification via notify-send."""
    if not command_exists("notify-send"):
        return
    try:
        subprocess.Popen(
            [
                "notify-send",
                "--app-name=Gemdesk",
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
                    fd = tempfile.NamedTemporaryFile(prefix="gemdesk-clip-", suffix=f".{ext}", delete=False)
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
                    fd = tempfile.NamedTemporaryFile(prefix="gemdesk-clip-", suffix=f".{ext}", delete=False)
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


def capture_screenshot(mode: str = "region") -> tuple[str | None, str]:
    """Capture a screenshot with KDE Spectacle.

    mode: 'region' | 'active' | 'full'
    Returns (path_or_none, error_message).
    """
    if not command_exists("spectacle"):
        return None, "spectacle n'est pas installé"
    flag = {"region": "-r", "active": "-a", "full": "-f"}.get(mode, "-r")
    fd = tempfile.NamedTemporaryFile(prefix="gemdesk-shot-", suffix=".png", delete=False)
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
        fd = tempfile.NamedTemporaryFile(prefix="gemdesk-voice-", suffix=".wav", delete=False)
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
