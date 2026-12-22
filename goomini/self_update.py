"""Helpers for AppImage update detection, GitHub Releases checking, and atomic self-update."""

from __future__ import annotations

import hashlib
import json
import os
import re
import ssl
import stat
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import __version__
from .config import clean_subprocess_env

_VER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)")
_ASSET_VER_RE = re.compile(r"Goomini-(.+?)(?:-(?:stable|unstable))?-x86_64\.AppImage$")
_USER_AGENT = f"goomini-updater/{__version__}"
DEFAULT_REPO = "Hydro74000/goomini"

_LINUX_CA_BUNDLES = (
    "/etc/pki/tls/certs/ca-bundle.crt",                    # Fedora / Bazzite / RHEL
    "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem",   # Fedora / RHEL p11-kit
    "/etc/ssl/certs/ca-certificates.crt",                  # Debian / Ubuntu / Arch
    "/etc/ssl/ca-bundle.pem",                              # openSUSE
    "/etc/ssl/cert.pem",                                   # Alpine / generic
)


def resolve_ca_bundle() -> str | None:
    """Locate a valid system TLS CA bundle across Linux distributions (critical for AppImages)."""
    for env_key in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
        val = os.environ.get(env_key, "").strip()
        if val and Path(val).is_file():
            return val
    for candidate in _LINUX_CA_BUNDLES:
        if Path(candidate).is_file():
            return candidate
    try:
        import certifi  # type: ignore[import-not-found]

        cpath = certifi.where()
        if cpath and Path(cpath).is_file():
            return cpath
    except Exception:
        pass
    return None


def build_ssl_context() -> ssl.SSLContext:
    """Build a verified TLS SSLContext that works in Ubuntu-built AppImages running on Fedora/Bazzite."""
    ca_file = resolve_ca_bundle()
    if ca_file:
        return ssl.create_default_context(cafile=ca_file)
    return ssl.create_default_context()


@dataclass
class ReleaseInfo:
    channel: str
    tag: str
    version: str
    asset_name: str
    asset_url: str
    sha256_url: str
    html_url: str
    notes: str = ""
    asset_digest: str = ""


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


def detect_channel(configured: str = "auto", current_version: str = "", appimage_name: str = "") -> str:
    if configured in ("stable", "unstable"):
        return configured
    probe = f"{current_version} {appimage_name}".lower()
    if any(tok in probe for tok in ("unstable", "devel", "alpha", "beta", "rc", "nightly")):
        return "unstable"
    return "stable"


def extract_asset_version(asset_name: str, fallback: str = "") -> str:
    m = _ASSET_VER_RE.match(asset_name)
    return m.group(1) if m else fallback


def parse_sha256_text(text: str) -> str:
    for line in text.splitlines():
        token = line.strip().split()
        if token and re.fullmatch(r"[0-9a-fA-F]{64}", token[0]):
            return token[0].lower()
    return ""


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


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def parse_github_release(data: dict, channel: str) -> ReleaseInfo | None:
    tag = str(data.get("tag_name") or "")
    html_url = str(data.get("html_url") or "")
    notes = str(data.get("body") or "")
    assets = data.get("assets") or []

    app_asset = None
    sha_asset = None
    for a in assets:
        name = str(a.get("name") or "")
        if name.endswith("-x86_64.AppImage"):
            app_asset = a
        elif name.endswith("-x86_64.AppImage.sha256"):
            sha_asset = a

    if app_asset is None:
        return None

    asset_name = str(app_asset.get("name") or "")
    asset_url = str(app_asset.get("browser_download_url") or "")
    sha_url = str(sha_asset.get("browser_download_url") or "") if sha_asset else ""
    raw_digest = str(app_asset.get("digest") or "")
    digest = raw_digest.split(":", 1)[1].lower() if raw_digest.startswith("sha256:") else ""
    ver = extract_asset_version(asset_name, tag.lstrip("v"))
    return ReleaseInfo(
        channel=channel,
        tag=tag,
        version=ver,
        asset_name=asset_name,
        asset_url=asset_url,
        sha256_url=sha_url,
        html_url=html_url,
        notes=notes[:1200],
        asset_digest=digest,
    )


def fetch_latest_release(channel: str = "stable", repo: str = DEFAULT_REPO, timeout: float = 15.0) -> tuple[ReleaseInfo | None, str]:
    """Query GitHub Releases API for the target channel ('stable' or 'unstable')."""
    if channel == "unstable":
        url = f"https://api.github.com/repos/{repo}/releases?per_page=20"
    else:
        url = f"https://api.github.com/repos/{repo}/releases/latest"

    req = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": _USER_AGENT},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=build_ssl_context()) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return None, f"HTTP {exc.code} ({exc.reason})"
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        return None, str(exc)

    if channel == "unstable":
        if not isinstance(payload, list):
            return None, "Réponse GitHub Releases inattendue."
        candidates = [r for r in payload if isinstance(r, dict) and r.get("prerelease") and not r.get("draft")]
        candidates.sort(key=lambda r: str(r.get("published_at") or r.get("created_at") or ""), reverse=True)
        for data in candidates:
            info = parse_github_release(data, channel)
            if info is not None:
                return info, ""
        return None, "Aucune pre-release AppImage trouvée."

    info = parse_github_release(payload, channel)
    if info is None:
        return None, f"Aucun asset AppImage trouvé pour le canal {channel}."
    return info, ""


def is_release_update_available(
    release: ReleaseInfo,
    current_version: str,
    *,
    current_digest: str = "",
) -> bool:
    """Determine if a fetched ReleaseInfo is newer/different from the running build."""
    if release.channel == "stable":
        if is_newer_version(release.version, current_version):
            return True
        if current_digest and release.asset_digest and current_digest.lower() != release.asset_digest.lower():
            # Same SemVer rebuilt on stable rolling channel -> offer only if digest differs
            curr_t = parse_version_tuple(current_version)
            rel_t = parse_version_tuple(release.version)
            if curr_t is not None and rel_t is not None and rel_t >= curr_t:
                return True
        return False

    # unstable: compare digest when running an AppImage, otherwise compare version string
    if current_digest and release.asset_digest:
        return current_digest.lower() != release.asset_digest.lower()
    if is_newer_version(release.version, current_version):
        return True
    return bool(release.version and release.version != current_version)


def download_and_replace_appimage(
    release: ReleaseInfo,
    target_path: Path | None = None,
    *,
    on_progress: Callable[[int], None] | None = None,
    timeout: float = 60.0,
) -> tuple[bool, str]:
    """Download an AppImage next to target_path, verify SHA-256, and atomically replace it."""
    target = target_path or current_appimage_path()
    if target is None:
        return False, "Mise à jour automatique disponible uniquement depuis l'AppImage."

    expected_sha = release.asset_digest
    ssl_ctx = build_ssl_context()
    if not expected_sha and release.sha256_url:
        try:
            req = urllib.request.Request(release.sha256_url, headers={"User-Agent": _USER_AGENT})
            with urllib.request.urlopen(req, timeout=15.0, context=ssl_ctx) as resp:
                expected_sha = parse_sha256_text(resp.read().decode("utf-8", errors="replace"))
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return False, f"Impossible de récupérer l'empreinte SHA-256 : {exc}"

    if not expected_sha:
        return False, "Aucune empreinte SHA-256 disponible pour vérifier la mise à jour."

    tmp_path = target.parent / f".{target.name}.update.part"
    try:
        req = urllib.request.Request(release.asset_url, headers={"User-Agent": _USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout, context=ssl_ctx) as resp:
            total = int(resp.headers.get("Content-Length") or 0)
            written = 0
            last_pct = -1
            hasher = hashlib.sha256()
            with tmp_path.open("wb") as out:
                while True:
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
                    hasher.update(chunk)
                    written += len(chunk)
                    if on_progress and total > 0:
                        pct = min(100, int(written * 100 / total))
                        if pct != last_pct:
                            last_pct = pct
                            on_progress(pct)
        actual_sha = hasher.hexdigest().lower()
        if actual_sha != expected_sha.lower():
            tmp_path.unlink(missing_ok=True)
            return False, f"Empreinte SHA-256 invalide (attendu {expected_sha[:12]}…, reçu {actual_sha[:12]}…)."
        tmp_path.chmod(tmp_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        tmp_path.replace(target)
        if on_progress:
            on_progress(100)
        return True, f"Mise à jour {release.version} installée et vérifiée (SHA-256 OK)."
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        tmp_path.unlink(missing_ok=True)
        return False, f"Échec du téléchargement : {exc}"


def spawn_replacement_process(extra_args: list[str] | None = None) -> bool:
    """Spawn the updated AppImage (or current launcher) detached with --replace."""
    import sys

    appimage = current_appimage_path()
    if appimage is not None:
        cmd = [str(appimage), "--replace", *(extra_args or [])]
    else:
        cmd = [sys.executable, "-m", "goomini", "--replace", *(extra_args or [])]
    try:
        env = clean_subprocess_env()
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
