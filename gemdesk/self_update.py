"""Helpers for AppImage update detection and version comparison."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

_VER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)")


def parse_version_tuple(ver: str) -> tuple[int, int, int] | None:
    m = _VER_RE.match(ver.strip().lstrip("v"))
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def is_newer_version(candidate: str, current: str) -> bool:
    """Return True if candidate SemVer (major.minor.patch) is strictly newer than current."""
    cand = parse_version_tuple(candidate)
    curr = parse_version_tuple(current)
    if cand is None or curr is None:
        return False
    return cand > curr


def current_appimage_path() -> Path | None:
    raw = os.environ.get("APPIMAGE", "").strip()
    if not raw:
        return None
    p = Path(raw).expanduser()
    return p if p.exists() else None


def appimage_fingerprint(path: Path | None = None) -> tuple[int, int, int] | None:
    """Return (inode, size, mtime_ns) for detecting atomic AppImage replacement."""
    target = path or current_appimage_path()
    if target is None:
        return None
    try:
        st = target.stat()
        return (st.st_ino, st.st_size, st.st_mtime_ns)
    except OSError:
        return None


def spawn_replacement_process(extra_args: list[str] | None = None) -> bool:
    """Spawn the updated AppImage (or current launcher) detached with --replace."""
    import sys

    appimage = current_appimage_path()
    if appimage is not None:
        cmd = [str(appimage), "--replace", *(extra_args or [])]
    else:
        cmd = [sys.executable, "-m", "gemdesk", "--replace", *(extra_args or [])]
    try:
        env = os.environ.copy()
        # Avoid leaking temporary mount env into the fresh AppImage launch
        if appimage is not None:
            for k in ("APPDIR", "OWD", "ARGV0"):
                env.pop(k, None)
        subprocess.Popen(
            cmd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except OSError:
        return False
