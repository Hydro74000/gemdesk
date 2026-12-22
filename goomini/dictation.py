"""Voice dictation (Quick Write) helpers: local Whisper detection, Wayland text injection, and prompts."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from typing import Any, Callable

from .config import cache_dir, clean_subprocess_env

WHISPER_MODELS: tuple[str, ...] = ("tiny", "base", "small", "medium", "large-v3-turbo")

WHISPER_MODEL_SIZES: dict[str, str] = {
    "tiny": "~75 MB",
    "base": "~142 MB",
    "small": "~466 MB",
    "medium": "~1.5 GB",
    "large-v3-turbo": "~1.6 GB",
}

WHISPER_MODEL_URLS: dict[str, str] = {
    "tiny": "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.bin",
    "base": "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin",
    "small": "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin",
    "medium": "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-medium.bin",
    "large-v3-turbo": "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin",
}

_FENCE_RE = re.compile(r"^```[a-zA-Z0-9_-]*\s*\n(.*?)\n```$", re.DOTALL)


def whisper_cache_dir() -> Path:
    return cache_dir() / "whisper"


def whisper_model_path(model_name: str) -> Path:
    raw = str(model_name or "base").strip()
    if raw.endswith(".bin") or "/" in raw:
        return Path(raw).expanduser()
    safe = raw if raw in WHISPER_MODELS else "base"
    return whisper_cache_dir() / f"ggml-{safe}.bin"


def list_local_whisper_models() -> list[str]:
    found: list[str] = []
    d = whisper_cache_dir()
    if d.is_dir():
        for name in WHISPER_MODELS:
            p = d / f"ggml-{name}.bin"
            if p.is_file() and p.stat().st_size > 1024 * 1024:
                found.append(name)
        for p in sorted(d.glob("*.bin")):
            if p.is_file() and p.stat().st_size > 1024 * 1024:
                label = p.stem.removeprefix("ggml-")
                if label not in found:
                    found.append(label)
    return found


def detect_whisper_backend(custom_command: str = "") -> dict[str, Any]:
    """Detect an externally installed Whisper CLI without bundling or downloading anything."""
    candidates: list[str] = []
    custom = str(custom_command or "").strip()
    if custom:
        candidates.append(custom)
    candidates.extend(("whisper-cli", "whisper-cpp", "main-whisper", "faster-whisper", "whisper"))

    local_bin = Path.home() / ".local" / "bin"
    found_path = ""
    found_kind = "none"
    for cand in candidates:
        resolved = ""
        p = Path(cand).expanduser()
        if ("/" in cand or p.is_absolute()) and p.is_file() and os.access(p, os.X_OK):
            resolved = str(p.resolve())
        else:
            which = shutil.which(cand)
            if which:
                resolved = which
            elif (local_bin / cand).is_file() and os.access(local_bin / cand, os.X_OK):
                resolved = str((local_bin / cand).resolve())
        if resolved:
            found_path = resolved
            base = Path(resolved).name.lower()
            if "whisper-cli" in base or "whisper-cpp" in base or "cpp" in base or cand == "main-whisper":
                found_kind = "whisper-cli"
            elif "faster" in base:
                found_kind = "faster-whisper"
            else:
                found_kind = "whisper"
            break

    return {
        "available": found_kind != "none",
        "kind": found_kind,
        "path": found_path,
        "models": list_local_whisper_models(),
        "cacheDir": str(whisper_cache_dir()),
    }


def _find_ydotool_socket() -> str:
    candidates: list[str] = []
    env_sock = os.environ.get("YDOTOOL_SOCKET", "").strip()
    if env_sock:
        candidates.append(env_sock)
    xdg_rt = os.environ.get("XDG_RUNTIME_DIR", "").strip()
    if xdg_rt:
        candidates.append(str(Path(xdg_rt) / ".ydotool_socket"))
    candidates.append("/tmp/.ydotool_socket")
    for cand in candidates:
        if Path(cand).exists():
            return cand
    return ""


def detect_injection_backend() -> dict[str, Any]:
    """Detect available Wayland/X11 keystroke injection tool for auto-paste."""
    is_wayland = bool(os.environ.get("WAYLAND_DISPLAY")) or os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"

    if is_wayland and shutil.which("wtype"):
        return {"available": True, "tool": "wtype", "socket": "", "detail": "wtype"}

    if shutil.which("ydotool"):
        sock = _find_ydotool_socket()
        if sock:
            return {"available": True, "tool": "ydotool", "socket": sock, "detail": f"ydotool ({sock})"}
        return {
            "available": False,
            "tool": "ydotool-no-daemon",
            "socket": "",
            "detail": "ydotool présent mais ydotoold arrêté",
        }

    if not is_wayland and shutil.which("xdotool"):
        return {"available": True, "tool": "xdotool", "socket": "", "detail": "xdotool"}

    return {"available": False, "tool": "clipboard-only", "socket": "", "detail": "Presse-papiers seul"}


def build_dictation_prompt(*, cleanup: bool = True, language: str = "auto", edit_selection: str = "") -> str:
    """Build a strict prompt for Gemini transcription/cleanup or voice-based selection editing."""
    lang = str(language or "auto").strip()
    if lang and lang.lower() != "auto":
        lang_rule = f"Écris impérativement le résultat dans la langue : {lang}."
    else:
        lang_rule = "Conserve automatiquement la langue parlée dans l'audio (ou celle demandée explicitement)."

    if edit_selection:
        return (
            "Tu es un assistant d'édition vocale rapide. "
            "L'audio joint contient une instruction vocale de l'utilisateur pour modifier le texte sélectionné ci-dessous.\n"
            f"{lang_rule}\n"
            "Règles strictes :\n"
            "- Applique uniquement l'instruction vocale au texte sélectionné.\n"
            "- Renvoie EXCLUSIVEMENT le texte final réécrit, prêt à remplacer la sélection.\n"
            "- Aucun préambule, aucune explication, aucun guillemet autour, aucun bloc Markdown ```.\n\n"
            "Texte sélectionné :\n"
            f"{edit_selection}"
        )

    if cleanup:
        return (
            "Tu es un moteur de dictée vocale intelligente (type Quick Write). "
            "Transcris l'audio joint et nettoie-le proprement : "
            "supprime les hésitations (euh, hum, ben…), les répétitions involontaires et les faux départs ; "
            "garde les autocorrections finales de l'utilisateur ; ajoute la ponctuation et les majuscules naturelles.\n"
            f"{lang_rule}\n"
            "Règles strictes :\n"
            "- Ne réponds pas au contenu et n'exécute pas d'action : transcris seulement ce que l'utilisateur dicte.\n"
            "- Renvoie EXCLUSIVEMENT le texte final prêt à coller.\n"
            "- Aucun préambule, aucune explication, aucun guillemet autour, aucun bloc Markdown ```."
        )

    return (
        "Transcris fidèlement mot pour mot l'audio joint avec la ponctuation naturelle. "
        f"{lang_rule}\n"
        "Règles strictes :\n"
        "- Renvoie EXCLUSIVEMENT la transcription brute.\n"
        "- Aucun préambule, aucune explication, aucun guillemet autour, aucun bloc Markdown ```."
    )


def build_cleanup_prompt(raw_text: str, *, language: str = "auto") -> str:
    """Build a text-only cleanup prompt (used after local Whisper transcription when cleanup is enabled)."""
    lang = str(language or "auto").strip()
    lang_rule = f"Conserve la langue : {lang}." if lang and lang.lower() != "auto" else "Conserve la langue d'origine."
    return (
        "Nettoie cette dictée vocale brute : supprime les hésitations, répétitions et faux départs, "
        "garde les autocorrections finales et corrige la ponctuation.\n"
        f"{lang_rule}\n"
        "Renvoie EXCLUSIVEMENT le texte final nettoyé, sans préambule, sans explication, sans guillemets ni bloc Markdown ```.\n\n"
        f"{raw_text}"
    )


def clean_transcript_output(raw: str) -> str:
    """Strip accidental Markdown fences, outer whitespace, or wrapper quotes from LLM dictation output."""
    text = str(raw or "").strip()
    if not text:
        return ""
    m = _FENCE_RE.match(text)
    if m:
        text = m.group(1).strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ('"', "«"):
        if text[0] == '"' and text.count('"') == 2:
            text = text[1:-1].strip()
    if text.startswith("«") and text.endswith("»") and text.count("«") == 1 and text.count("»") == 1:
        text = text[1:-1].strip()
    return text


def read_selected_text(timeout: float = 1.0) -> str:
    """Read the currently highlighted text via Wayland primary selection (or X11 xclip/xsel)."""
    env = clean_subprocess_env()
    commands = []
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-paste"):
        commands.append(["wl-paste", "--primary", "--no-newline"])
    if shutil.which("xclip"):
        commands.append(["xclip", "-o", "-selection", "primary"])
    if shutil.which("xsel"):
        commands.append(["xsel", "-o", "-p"])
    for cmd in commands:
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
                env=env,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout
        except (OSError, subprocess.TimeoutExpired):
            continue
    return ""


def _write_clipboard(text: str, env: dict[str, str]) -> bool:
    if shutil.which("wl-copy"):
        try:
            proc = subprocess.run(
                ["wl-copy"],
                input=text,
                text=True,
                timeout=5,
                check=False,
                env=env,
            )
            if proc.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            pass
    if shutil.which("xclip"):
        try:
            proc = subprocess.run(
                ["xclip", "-selection", "clipboard"],
                input=text,
                text=True,
                timeout=5,
                check=False,
                env=env,
            )
            if proc.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            pass
    return False


def simulate_paste(env: dict[str, str] | None = None) -> tuple[bool, str, str]:
    """Simulate Ctrl+V into the currently focused window. Returns (ok, tool, error)."""
    info = detect_injection_backend()
    tool = str(info.get("tool", "clipboard-only"))
    if not info.get("available"):
        return False, tool, str(info.get("detail") or "Outil d'injection indisponible")

    sub_env = dict(env or clean_subprocess_env())
    if tool == "wtype":
        cmd = ["wtype", "-M", "ctrl", "v", "-m", "ctrl"]
    elif tool == "ydotool":
        if info.get("socket"):
            sub_env["YDOTOOL_SOCKET"] = str(info["socket"])
        # Linux evdev keycodes: 29 = KEY_LEFTCTRL, 47 = KEY_V
        cmd = ["ydotool", "key", "29:1", "47:1", "47:0", "29:0"]
    elif tool == "xdotool":
        cmd = ["xdotool", "key", "--clearmodifiers", "ctrl+v"]
    else:
        return False, tool, "Outil d'injection non pris en charge"

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=False, env=sub_env)
        if proc.returncode == 0:
            return True, tool, ""
        err = (proc.stderr or proc.stdout).strip().splitlines()
        return False, tool, err[-1][:140] if err else f"{tool} exit {proc.returncode}"
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, tool, str(exc)


def copy_and_paste_text(text: str, *, auto_paste: bool = True) -> dict[str, Any]:
    """Copy dictated text to clipboard and optionally trigger Ctrl+V into the active window."""
    env = clean_subprocess_env()
    copied = _write_clipboard(text, env)
    pasted = False
    tool = "clipboard-only"
    error = ""
    if auto_paste and copied:
        pasted, tool, error = simulate_paste(env)
    return {
        "copied": copied,
        "pasted": pasted,
        "tool": tool,
        "error": error,
    }


def transcribe_with_whisper(
    wav_path: str,
    *,
    custom_command: str = "",
    model: str = "base",
    language: str = "auto",
    timeout: float = 120.0,
) -> tuple[bool, str, str]:
    """Transcribe a WAV file using an externally installed Whisper binary.

    Returns (ok, transcript_text, error_message).
    """
    audio = Path(wav_path)
    if not audio.is_file():
        return False, "", f"Fichier audio introuvable : {wav_path}"

    info = detect_whisper_backend(custom_command)
    if not info["available"]:
        return (
            False,
            "",
            "Whisper n'est pas installé. Installez whisper-cli (whisper.cpp) ou whisper, ou repassez sur Gemini.",
        )

    binary = str(info["path"])
    kind = str(info["kind"])
    env = clean_subprocess_env()
    lang = str(language or "auto").strip().lower()
    if "-" in lang:
        lang = lang.split("-", 1)[0]

    with tempfile.TemporaryDirectory(prefix="goomini-whisper-") as tmp_dir:
        out_base = Path(tmp_dir) / "out"
        if kind == "whisper-cli":
            model_file = whisper_model_path(model)
            if not model_file.is_file():
                return (
                    False,
                    "",
                    f"Modèle Whisper introuvable : {model_file.name}. Téléchargez-le dans Paramètres → Dictée.",
                )
            cmd = [
                binary,
                "-m",
                str(model_file),
                "-f",
                str(audio),
                "-otxt",
                "-of",
                str(out_base),
                "-nt",
                "-np",
            ]
            if lang and lang != "auto":
                cmd.extend(["-l", lang])
            else:
                cmd.extend(["-l", "auto"])
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False, env=env)
            except (OSError, subprocess.TimeoutExpired) as exc:
                return False, "", str(exc)
            txt_file = out_base.with_suffix(".txt")
            if proc.returncode != 0:
                err = (proc.stderr or proc.stdout).strip().splitlines()
                return False, "", err[-1][:180] if err else f"whisper-cli exit {proc.returncode}"
            if txt_file.is_file():
                return True, txt_file.read_text(encoding="utf-8", errors="replace").strip(), ""
            return True, (proc.stdout or "").strip(), ""

        # OpenAI `whisper` or `faster-whisper` style CLI
        cmd = [
            binary,
            str(audio),
            "--model",
            str(model or "base"),
            "--output_format",
            "txt",
            "--output_dir",
            tmp_dir,
        ]
        if lang and lang != "auto":
            cmd.extend(["--language", lang])
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False, env=env)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, "", str(exc)
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout).strip().splitlines()
            return False, "", err[-1][:180] if err else f"{kind} exit {proc.returncode}"
        txt_file = Path(tmp_dir) / f"{audio.stem}.txt"
        if txt_file.is_file():
            return True, txt_file.read_text(encoding="utf-8", errors="replace").strip(), ""
        return True, (proc.stdout or "").strip(), ""


def download_whisper_model(
    model_name: str,
    *,
    on_progress: Callable[[int, str], None] | None = None,
    timeout: float = 30.0,
) -> tuple[bool, str]:
    """Opt-in download of a whisper.cpp GGML model into ~/.cache/goomini/whisper/."""
    name = str(model_name or "base").strip()
    url = WHISPER_MODEL_URLS.get(name)
    if not url:
        return False, f"Modèle Whisper inconnu : {name}"

    from .self_update import build_ssl_context

    dest = whisper_model_path(name)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".bin.part")
    req = urllib.request.Request(url, headers={"User-Agent": "Goomini-Dictation"})
    try:
        ctx = build_ssl_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            total = int(resp.headers.get("Content-Length") or 0)
            read_bytes = 0
            last_pct = -1
            with tmp.open("wb") as fh:
                while True:
                    chunk = resp.read(128 * 1024)
                    if not chunk:
                        break
                    fh.write(chunk)
                    read_bytes += len(chunk)
                    if total > 0 and on_progress is not None:
                        pct = min(99, int(read_bytes * 100 / total))
                        if pct != last_pct:
                            last_pct = pct
                            on_progress(pct, f"{read_bytes // (1024 * 1024)} / {total // (1024 * 1024)} MB")
        tmp.replace(dest)
        if on_progress is not None:
            on_progress(100, str(dest.name))
        return True, str(dest)
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        return False, str(exc)
