"""Lightweight wrappers around agy CLI subcommands (usage, models, conversations, server)."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from typing import Any

from .config import clean_subprocess_env


@dataclass
class QuotaBucket:
    id: str
    name: str
    window: str
    remaining_fraction: float
    reset_time: str = ""
    description: str = ""

    @property
    def remaining_percent(self) -> int:
        return max(0, min(100, round(self.remaining_fraction * 100)))


@dataclass
class QuotaGroup:
    name: str
    description: str = ""
    buckets: list[QuotaBucket] = field(default_factory=list)


@dataclass
class UsageReport:
    groups: list[QuotaGroup] = field(default_factory=list)
    raw_text: str = ""
    error: str = ""

    def primary_5h_percent(self) -> int:
        for group in self.groups:
            if "gemini" in group.name.lower():
                for b in group.buckets:
                    if b.window == "5h":
                        return b.remaining_percent
        for group in self.groups:
            for b in group.buckets:
                if b.window == "5h":
                    return b.remaining_percent
        return -1

    def primary_weekly_percent(self) -> int:
        for group in self.groups:
            if "gemini" in group.name.lower():
                for b in group.buckets:
                    if b.window == "weekly":
                        return b.remaining_percent
        for group in self.groups:
            for b in group.buckets:
                if b.window == "weekly":
                    return b.remaining_percent
        return -1

    def to_dict(self) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "name": g.name,
                    "description": g.description,
                    "buckets": [
                        {
                            "id": b.id,
                            "name": b.name,
                            "window": b.window,
                            "remaining_fraction": b.remaining_fraction,
                            "remaining_percent": b.remaining_percent,
                            "reset_time": b.reset_time,
                            "description": b.description,
                        }
                        for b in g.buckets
                    ],
                }
                for g in self.groups
            ],
            "primary_5h": self.primary_5h_percent(),
            "primary_weekly": self.primary_weekly_percent(),
            "raw_text": self.raw_text,
            "error": self.error,
        }


def parse_usage_json(stdout: str) -> UsageReport:
    """Parse stdout from `agy usage --json`."""
    text = stdout.strip()
    if not text:
        return UsageReport(error="Empty usage output")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return UsageReport(error=f"Invalid JSON: {exc}", raw_text=text)

    if data.get("status") not in (None, "SUCCESS"):
        return UsageReport(error=str(data.get("error") or data.get("status")), raw_text=str(data.get("response", "")))

    groups: list[QuotaGroup] = []
    cmd_groups = ((data.get("command") or {}).get("data") or {}).get("groups") or []
    for grp in cmd_groups:
        buckets: list[QuotaBucket] = []
        for b in grp.get("buckets") or []:
            try:
                frac = float(b.get("remaining_fraction", 0.0))
            except (TypeError, ValueError):
                frac = 0.0
            buckets.append(
                QuotaBucket(
                    id=str(b.get("id", "")),
                    name=str(b.get("name", "")),
                    window=str(b.get("window", "")),
                    remaining_fraction=max(0.0, min(1.0, frac)),
                    reset_time=str(b.get("reset_time", "")),
                    description=str(b.get("description", "")),
                )
            )
        groups.append(
            QuotaGroup(
                name=str(grp.get("name", "")),
                description=str(grp.get("description", "")),
                buckets=buckets,
            )
        )
    return UsageReport(groups=groups, raw_text=str(data.get("response", "")))


def parse_models_output(stdout: str) -> list[dict[str, str]]:
    """Parse stdout from `agy models` into [{'id': ..., 'name': ...}]."""
    models: list[dict[str, str]] = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line or line.lower().startswith("fetching"):
            continue
        if "\t" in line:
            mid, label = line.split("\t", 1)
            models.append({"id": mid.strip(), "name": label.strip()})
    return models


_CONV_LINE_RE = re.compile(
    r"^([0-9a-fA-F-]{8,})\s+(\S+\s+\S+)\s+(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})\s+(\S+)\s+(.*)$"
)


def parse_conversations_output(stdout: str) -> list[dict[str, str]]:
    """Parse stdout from `agy conversations list --sort age`."""
    items: list[dict[str, str]] = []
    for line in stdout.splitlines():
        m = _CONV_LINE_RE.match(line.strip())
        if not m:
            continue
        cid, size, modified, status, title = m.groups()
        items.append(
            {
                "id": cid,
                "size": size.strip(),
                "modified": modified.strip(),
                "status": status.strip(),
                "title": title.strip() or cid[:8],
            }
        )
    return items


def fetch_usage(agy_binary: str = "agy", timeout: float = 20.0) -> UsageReport:
    try:
        proc = subprocess.run(
            [agy_binary, "usage", "--json"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=clean_subprocess_env(),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return UsageReport(error=str(exc))
    if proc.returncode != 0:
        return UsageReport(error=(proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}")
    return parse_usage_json(proc.stdout)


def fetch_models(agy_binary: str = "agy", timeout: float = 20.0) -> list[dict[str, str]]:
    try:
        proc = subprocess.run(
            [agy_binary, "models"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=clean_subprocess_env(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if proc.returncode != 0:
        return []
    return parse_models_output(proc.stdout)


def delete_conversation(conversation_id: str, agy_binary: str = "agy", timeout: float = 20.0) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            [agy_binary, "conversations", "clean", "--yes", conversation_id],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=clean_subprocess_env(),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    if proc.returncode != 0:
        return False, (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"
    return True, proc.stdout.strip()


_SAFE_SID_RE = re.compile(r"^[0-9a-zA-Z_-]{8,80}$")
_PBTXT_TITLE_RE = re.compile(r'^title\s*:\s*"(?:\\.|[^"\\])*"', re.MULTILINE)


def _escape_pbtxt_string(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", " ")
        .replace("\n", " ")
        .strip()
    )


def rename_conversation(
    conversation_id: str,
    new_title: str,
    *,
    annotations_dir: Any = None,
) -> tuple[bool, str]:
    """Rename a saved agy conversation by updating its annotation .pbtxt file atomically.

    Preserves any other annotation lines (pinned, starred, tags, etc.).
    """
    from pathlib import Path

    sid = conversation_id.strip()
    title = " ".join(new_title.replace("\r", " ").replace("\n", " ").split()).strip()
    if not _SAFE_SID_RE.match(sid):
        return False, "ID de conversation invalide."
    if not title:
        return False, "Le titre ne peut pas être vide."

    base = Path(annotations_dir) if annotations_dir is not None else (Path.home() / ".gemini" / "antigravity-cli" / "annotations")
    target = base / f"{sid}.pbtxt"
    escaped = _escape_pbtxt_string(title)
    new_line = f'title:"{escaped}"'

    try:
        base.mkdir(parents=True, exist_ok=True)
        if target.is_file():
            raw = target.read_text(encoding="utf-8", errors="replace")
            if _PBTXT_TITLE_RE.search(raw):
                updated = _PBTXT_TITLE_RE.sub(lambda _: new_line, raw, count=1)
            else:
                updated = (new_line + "\n" + raw).strip() + "\n"
        else:
            updated = new_line

        tmp = target.with_suffix(".pbtxt.tmp")
        tmp.write_text(updated, encoding="utf-8")
        tmp.replace(target)
        return True, title
    except OSError as exc:
        return False, str(exc)


def fetch_version(agy_binary: str = "agy", timeout: float = 10.0) -> str:
    try:
        proc = subprocess.run(
            [agy_binary, "--version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=clean_subprocess_env(),
        )
        return proc.stdout.strip() if proc.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def run_agy_update(
    agy_binary: str = "agy",
    timeout: float = 180.0,
    on_line: Any = None,
) -> tuple[bool, str]:
    """Run `agy update` and stream combined stdout/stderr lines.

    Returns (success, full_output).
    """
    lines: list[str] = []
    try:
        proc = subprocess.Popen(
            [agy_binary, "update"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=clean_subprocess_env(),
        )
    except OSError as exc:
        return False, str(exc)

    import threading

    timed_out = [False]

    def _kill_on_timeout() -> None:
        if proc.poll() is None:
            timed_out[0] = True
            proc.kill()

    timer = threading.Timer(timeout, _kill_on_timeout)
    timer.daemon = True
    timer.start()
    try:
        if proc.stdout is not None:
            for raw in proc.stdout:
                line = raw.rstrip("\r\n")
                lines.append(line)
                if on_line is not None:
                    on_line(line)
        code = proc.wait()
    finally:
        timer.cancel()
        if proc.stdout is not None:
            try:
                proc.stdout.close()
            except OSError:
                pass

    output = "\n".join(lines).strip()
    if timed_out[0]:
        return False, (output + "\nDélai dépassé.").strip()
    return code == 0, output or ("Mise à jour terminée." if code == 0 else f"Échec (code {code})")


_AUTH_EMAIL_RE = re.compile(r"Signed in as\s+([^\s()]+)", re.IGNORECASE)


def parse_auth_status(stdout: str, returncode: int = 0) -> tuple[bool, str, str]:
    """Parse stdout from `agy login --status`.

    Returns (signed_in, email_or_empty, raw_line).
    """
    text = stdout.strip()
    m = _AUTH_EMAIL_RE.search(text)
    if returncode == 0 and m:
        return True, m.group(1), text
    if returncode == 0 and text:
        return True, "", text
    return False, "", text


def fetch_auth_status(agy_binary: str = "agy", timeout: float = 10.0) -> tuple[bool, str, str]:
    try:
        proc = subprocess.run(
            [agy_binary, "login", "--status"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=clean_subprocess_env(),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, "", str(exc)
    combined = (proc.stdout + "\n" + proc.stderr).strip()
    return parse_auth_status(combined, proc.returncode)


def logout_agy(agy_binary: str = "agy", timeout: float = 20.0) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            [agy_binary, "logout"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=clean_subprocess_env(),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    out = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode == 0, out or ("Déconnecté." if proc.returncode == 0 else f"Échec (code {proc.returncode})")


def login_agy(
    agy_binary: str = "agy",
    timeout: float = 180.0,
    on_line: Any = None,
) -> tuple[bool, str]:
    """Run official `agy login` (opens browser OAuth flow) and stream output lines."""
    lines: list[str] = []
    try:
        proc = subprocess.Popen(
            [agy_binary, "login"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=clean_subprocess_env(),
        )
    except OSError as exc:
        return False, str(exc)

    import threading

    timed_out = [False]

    def _kill() -> None:
        if proc.poll() is None:
            timed_out[0] = True
            proc.kill()

    timer = threading.Timer(timeout, _kill)
    timer.daemon = True
    timer.start()
    try:
        if proc.stdout is not None:
            for raw in proc.stdout:
                line = raw.rstrip("\r\n")
                lines.append(line)
                if on_line is not None:
                    on_line(line)
        code = proc.wait()
    finally:
        timer.cancel()
        if proc.stdout is not None:
            try:
                proc.stdout.close()
            except OSError:
                pass

    out = "\n".join(lines).strip()
    if timed_out[0]:
        return False, (out + "\nDélai de connexion dépassé.").strip()
    return code == 0, out or ("Connexion réussie." if code == 0 else f"Échec (code {code})")
