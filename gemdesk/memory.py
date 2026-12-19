"""Manager for Antigravity / agy persistent memory, rules, and knowledge files.

Covers both:
  - System/global scope:
      ~/.gemini/{AGENTS,GEMINI}.md
      ~/.gemini/config/{AGENTS,GEMINI}.md
      ~/.gemini/config/rules/*.md        (YAML frontmatter with trigger required)
      ~/.gemini/antigravity-cli/knowledge/*.md
  - Current project scope:
      <cwd>/{AGENTS,GEMINI}.md
      <cwd>/.agents/{AGENTS,GEMINI}.md
      <cwd>/.agents/rules/*.md           (YAML frontmatter with trigger required)
      <cwd>/.agent/rules/*.md            (legacy path, read/editable)
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

VALID_TRIGGERS = ("always_on", "model_decision", "glob", "manual")
_SLUG_RE = re.compile(r"[^a-zA-Z0-9._-]+")


def _estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Parse minimal leading YAML frontmatter (`--- ... ---`) into (meta, body)."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.startswith("---\n"):
        return {}, normalized
    end_idx = normalized.find("\n---", 4)
    if end_idx == -1:
        return {}, normalized
    after = normalized[end_idx + 4 :]
    if after.startswith("\n"):
        body = after[1:]
    elif after == "":
        body = ""
    else:
        return {}, normalized

    meta: dict[str, str] = {}
    for raw_line in normalized[4:end_idx].splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, val = line.split(":", 1)
        k = key.strip()
        v = val.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in ('"', "'"):
            v = v[1:-1]
        if k == "glob":
            k = "globs"
        meta[k] = v
    return meta, body


def compose_frontmatter(meta: dict[str, str], body: str) -> str:
    """Serialize clean YAML frontmatter followed by the Markdown body."""
    lines: list[str] = ["---"]
    trigger = meta.get("trigger", "").strip()
    if trigger:
        lines.append(f"trigger: {trigger}")
    desc = meta.get("description", "").strip()
    if desc:
        escaped = desc.replace('"', '\\"')
        lines.append(f'description: "{escaped}"')
    globs = meta.get("globs", "").strip()
    if globs and trigger == "glob":
        escaped = globs.replace('"', '\\"')
        lines.append(f'globs: "{escaped}"')
    lines.append("---")
    body_clean = body.replace("\r\n", "\n").replace("\r", "\n").lstrip("\n")
    if body_clean:
        return "\n".join(lines) + "\n\n" + body_clean
    return "\n".join(lines) + "\n"


def _entry_from_path(path: Path, *, scope: str, kind: str, requires_frontmatter: bool) -> dict[str, Any]:
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
        stat = path.stat()
        size_bytes = stat.st_size
        modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
    except OSError:
        content = ""
        size_bytes = 0
        modified = ""

    meta, body = parse_frontmatter(content)
    trigger = meta.get("trigger", "")
    valid_fm = True
    if requires_frontmatter:
        valid_fm = trigger in VALID_TRIGGERS

    return {
        "id": str(path.resolve()),
        "scope": scope,
        "kind": kind,
        "name": path.name,
        "path": str(path.resolve()),
        "trigger": trigger if requires_frontmatter else (trigger or "always_on"),
        "description": meta.get("description") or meta.get("summary", ""),
        "globs": meta.get("globs", ""),
        "content": content,
        "body": body if meta else content,
        "requiresFrontmatter": requires_frontmatter,
        "validFrontmatter": valid_fm,
        "sizeBytes": size_bytes,
        "modified": modified,
        "tokenEstimate": _estimate_tokens(content),
    }


def allowed_memory_roots(cwd: str, *, home: Path | None = None) -> list[Path]:
    h = (home or Path.home()).resolve()
    roots = [
        h / ".gemini",
        h / ".gemini" / "config",
        h / ".gemini" / "config" / "rules",
        h / ".gemini" / "antigravity-cli" / "knowledge",
    ]
    if cwd:
        p = Path(cwd).expanduser().resolve()
        roots.extend([p, p / ".agents", p / ".agents" / "rules", p / ".agent" / "rules"])
    return roots


def list_memory_entries(cwd: str = "", *, home: Path | None = None) -> list[dict[str, Any]]:
    """Discover all existing system and project memory/rule/knowledge Markdown files."""
    h = (home or Path.home()).resolve()
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add_if_exists(path: Path, scope: str, kind: str, req_fm: bool) -> None:
        if not path.is_file():
            return
        key = str(path.resolve())
        if key in seen:
            return
        seen.add(key)
        entries.append(_entry_from_path(path, scope=scope, kind=kind, requires_frontmatter=req_fm))

    # System / global standalone files
    for base in (h / ".gemini", h / ".gemini" / "config"):
        for fname in ("AGENTS.md", "GEMINI.md"):
            add_if_exists(base / fname, "system", "file", False)

    # System modular rules
    sys_rules = h / ".gemini" / "config" / "rules"
    if sys_rules.is_dir():
        for p in sorted(sys_rules.glob("*.md")):
            add_if_exists(p, "system", "rule", True)

    # System knowledge files
    sys_knowledge = h / ".gemini" / "antigravity-cli" / "knowledge"
    if sys_knowledge.is_dir():
        for p in sorted(sys_knowledge.glob("*.md")):
            add_if_exists(p, "system", "knowledge", False)

    # Project scope files
    if cwd:
        proj = Path(cwd).expanduser()
        if proj.is_dir():
            for base in (proj, proj / ".agents"):
                for fname in ("AGENTS.md", "GEMINI.md"):
                    add_if_exists(base / fname, "project", "file", False)
            for rdir in (proj / ".agents" / "rules", proj / ".agent" / "rules"):
                if rdir.is_dir():
                    for p in sorted(rdir.glob("*.md")):
                        add_if_exists(p, "project", "rule", True)

    return entries


def _is_path_allowed(target: Path, roots: list[Path]) -> bool:
    resolved = target.resolve()
    for root in roots:
        r = root.resolve()
        if resolved == r or r in resolved.parents:
            return True
    return False


def _sanitize_md_name(name: str) -> str:
    raw = name.strip()
    if raw.endswith(".md"):
        raw = raw[:-3]
    slug = _SLUG_RE.sub("_", raw).strip("._-")
    if not slug:
        return ""
    return f"{slug}.md"


def save_memory_entry(
    path_str: str,
    body: str,
    *,
    trigger: str = "",
    description: str = "",
    globs: str = "",
    requires_frontmatter: bool = False,
    allowed_roots: list[Path] | None = None,
) -> tuple[bool, str]:
    """Atomically write a memory/rule/knowledge Markdown file."""
    target = Path(path_str).expanduser()
    if target.suffix.lower() != ".md":
        return False, "Seuls les fichiers .md sont gérés."
    if allowed_roots is not None and not _is_path_allowed(target, allowed_roots):
        return False, f"Chemin non autorisé : {target}"

    if requires_frontmatter:
        trig = trigger.strip() or "always_on"
        if trig not in VALID_TRIGGERS:
            return False, f"Trigger invalide : {trig} (attendu : {', '.join(VALID_TRIGGERS)})"
        text = compose_frontmatter({"trigger": trig, "description": description, "globs": globs}, body)
    elif description.strip() or trigger.strip():
        meta: dict[str, str] = {}
        if trigger.strip() in VALID_TRIGGERS:
            meta["trigger"] = trigger.strip()
        if description.strip():
            meta["description"] = description.strip()
        if globs.strip() and meta.get("trigger") == "glob":
            meta["globs"] = globs.strip()
        text = compose_frontmatter(meta, body) if meta else body
    else:
        text = body

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".md.tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(target)
        return True, str(target.resolve())
    except OSError as exc:
        return False, str(exc)


def create_memory_entry(
    scope: str,
    kind: str,
    name: str,
    cwd: str,
    *,
    body: str = "",
    trigger: str = "always_on",
    description: str = "",
    globs: str = "",
    home: Path | None = None,
) -> tuple[bool, str, str]:
    """Create a new memory/rule/knowledge file.

    Returns (ok, path_or_empty, message).
    """
    h = (home or Path.home()).resolve()
    if scope not in ("system", "project"):
        return False, "", f"Portée invalide : {scope}"

    if kind == "file":
        upper = name.strip().upper()
        fname = "AGENTS.md" if upper.startswith("AGENT") else "GEMINI.md"
        if scope == "system":
            target = h / ".gemini" / fname
        else:
            if not cwd or not Path(cwd).is_dir():
                return False, "", "Aucun dossier projet valide."
            target = Path(cwd).resolve() / fname
        req_fm = False
    elif kind == "rule":
        fname = _sanitize_md_name(name)
        if not fname:
            return False, "", "Nom de règle invalide."
        if scope == "system":
            target = h / ".gemini" / "config" / "rules" / fname
        else:
            if not cwd or not Path(cwd).is_dir():
                return False, "", "Aucun dossier projet valide."
            target = Path(cwd).resolve() / ".agents" / "rules" / fname
        req_fm = True
    elif kind == "knowledge":
        if scope != "system":
            return False, "", "Les notes knowledge sont uniquement au niveau système."
        fname = _sanitize_md_name(name)
        if not fname:
            return False, "", "Nom de note invalide."
        target = h / ".gemini" / "antigravity-cli" / "knowledge" / fname
        req_fm = False
    else:
        return False, "", f"Type invalide : {kind}"

    if target.exists():
        return False, str(target), f"Le fichier existe déjà : {target.name}"

    ok, res = save_memory_entry(
        str(target),
        body,
        trigger=trigger,
        description=description,
        globs=globs,
        requires_frontmatter=req_fm,
        allowed_roots=allowed_memory_roots(cwd, home=h),
    )
    if ok:
        return True, res, f"Créé : {target.name}"
    return False, "", res


def delete_memory_entry(path_str: str, *, cwd: str = "", home: Path | None = None) -> tuple[bool, str]:
    """Delete a memory/rule/knowledge file safely inside allowed roots."""
    target = Path(path_str).expanduser()
    if target.suffix.lower() != ".md":
        return False, "Seuls les fichiers .md peuvent être supprimés."
    roots = allowed_memory_roots(cwd, home=home)
    if not _is_path_allowed(target, roots):
        return False, f"Refus de supprimer hors des dossiers mémoire : {target}"
    if not target.is_file():
        return False, "Fichier introuvable."
    try:
        target.unlink()
        return True, f"Supprimé : {target.name}"
    except OSError as exc:
        return False, str(exc)


def promote_to_memory(
    title: str,
    body: str,
    *,
    target: str = "knowledge",
    cwd: str = "",
    trigger: str = "model_decision",
    description: str = "",
    home: Path | None = None,
) -> tuple[bool, str, str]:
    """Promote text from a conversation into persistent memory.

    target:
      - "knowledge"    -> ~/.gemini/antigravity-cli/knowledge/<slug>.md
      - "system_rule"  -> ~/.gemini/config/rules/<slug>.md
      - "project_rule" -> <cwd>/.agents/rules/<slug>.md

    Returns (ok, path_or_empty, message).
    """
    h = (home or Path.home()).resolve()
    clean_title = " ".join(title.replace("\r", " ").replace("\n", " ").split()).strip()
    clean_body = body.strip()
    if not clean_title:
        return False, "", "Le titre ne peut pas être vide."
    if not clean_body:
        return False, "", "Le contenu à mémoriser ne peut pas être vide."

    base_name = _sanitize_md_name(clean_title.lower())
    if not base_name:
        return False, "", "Nom de fichier invalide."
    stem = base_name[:-3]

    if target == "knowledge":
        scope, kind, dest_dir = "system", "knowledge", h / ".gemini" / "antigravity-cli" / "knowledge"
    elif target == "system_rule":
        scope, kind, dest_dir = "system", "rule", h / ".gemini" / "config" / "rules"
    elif target == "project_rule":
        if not cwd or not Path(cwd).is_dir():
            return False, "", "Aucun dossier projet valide."
        scope, kind, dest_dir = "project", "rule", Path(cwd).resolve() / ".agents" / "rules"
    else:
        return False, "", f"Destination invalide : {target}"

    candidate = stem
    idx = 2
    while (dest_dir / f"{candidate}.md").exists():
        candidate = f"{stem}_{idx}"
        idx += 1

    desc = description.strip() or clean_title
    md_body = clean_body if clean_body.lstrip().startswith("#") else f"# {clean_title}\n\n{clean_body}\n"
    trig = trigger.strip() if trigger.strip() in VALID_TRIGGERS else "model_decision"

    return create_memory_entry(
        scope,
        kind,
        candidate,
        cwd,
        body=md_body,
        trigger=trig,
        description=desc,
        home=h,
    )
