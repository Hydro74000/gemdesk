"""Unit tests for the agy memory, rules, and knowledge manager."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from gemdesk.memory import (
    allowed_memory_roots,
    compose_frontmatter,
    create_memory_entry,
    delete_memory_entry,
    list_memory_entries,
    parse_frontmatter,
    promote_to_memory,
    save_memory_entry,
)


class TestMemoryManager(unittest.TestCase):
    def test_frontmatter_roundtrip(self) -> None:
        raw = '---\ntrigger: glob\ndescription: "Python rules"\nglobs: "*.py"\n---\n\nAlways type hint.\n'
        meta, body = parse_frontmatter(raw)
        self.assertEqual(meta["trigger"], "glob")
        self.assertEqual(meta["description"], "Python rules")
        self.assertEqual(meta["globs"], "*.py")
        self.assertEqual(body.strip(), "Always type hint.")

        rebuilt = compose_frontmatter(meta, body)
        meta2, body2 = parse_frontmatter(rebuilt)
        self.assertEqual(meta2, meta)
        self.assertEqual(body2.strip(), "Always type hint.")

    def test_discover_system_and_project_and_warn_missing_fm(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            proj = Path(tmp) / "proj"
            (home / ".gemini" / "config" / "rules").mkdir(parents=True)
            (home / ".gemini" / "antigravity-cli" / "knowledge").mkdir(parents=True)
            (proj / ".agents" / "rules").mkdir(parents=True)

            (home / ".gemini" / "AGENTS.md").write_text("Global instructions", encoding="utf-8")
            (home / ".gemini" / "config" / "rules" / "bad.md").write_text("No frontmatter!", encoding="utf-8")
            (home / ".gemini" / "antigravity-cli" / "knowledge" / "notes.md").write_text("Note", encoding="utf-8")
            (proj / "GEMINI.md").write_text("Project instructions", encoding="utf-8")
            (proj / ".agents" / "rules" / "good.md").write_text(
                "---\ntrigger: always_on\ndescription: OK\n---\n\nBody\n",
                encoding="utf-8",
            )

            entries = list_memory_entries(str(proj), home=home)
            self.assertEqual(len(entries), 5)

            bad = next(e for e in entries if e["name"] == "bad.md")
            self.assertFalse(bad["validFrontmatter"])
            self.assertTrue(bad["requiresFrontmatter"])

            good = next(e for e in entries if e["name"] == "good.md")
            self.assertTrue(good["validFrontmatter"])
            self.assertEqual(good["scope"], "project")
            self.assertEqual(good["trigger"], "always_on")

    def test_create_save_delete_and_safety(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            proj = Path(tmp) / "proj"
            proj.mkdir(parents=True)

            ok, path, _ = create_memory_entry(
                "project",
                "rule",
                "style code",
                str(proj),
                trigger="model_decision",
                description="Style guide",
                body="Use clear names.",
                home=home,
            )
            self.assertTrue(ok)
            self.assertTrue(Path(path).exists())
            self.assertTrue(path.endswith(".agents/rules/style_code.md"))

            ok_save, _ = save_memory_entry(
                path,
                "Updated body.",
                trigger="always_on",
                description="Updated desc",
                requires_frontmatter=True,
                allowed_roots=allowed_memory_roots(str(proj), home=home),
            )
            self.assertTrue(ok_save)
            self.assertIn("trigger: always_on", Path(path).read_text(encoding="utf-8"))

            # Refuse deleting outside allowed memory roots
            outside = Path(tmp) / "outside.md"
            outside.write_text("keep", encoding="utf-8")
            ok_bad, _ = delete_memory_entry(str(outside), cwd=str(proj), home=home)
            self.assertFalse(ok_bad)
            self.assertTrue(outside.exists())

            ok_del, _ = delete_memory_entry(path, cwd=str(proj), home=home)
            self.assertTrue(ok_del)
            self.assertFalse(Path(path).exists())

    def test_promote_to_memory_targets_and_dedup_slug(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            proj = Path(tmp) / "proj"
            proj.mkdir(parents=True)

            ok1, p1, _ = promote_to_memory("Acces Jonsbo", "ssh jonsbo@192.168.1.50", target="knowledge", home=home)
            self.assertTrue(ok1)
            self.assertTrue(p1.endswith("knowledge/acces_jonsbo.md"))
            self.assertIn("# Acces Jonsbo", Path(p1).read_text(encoding="utf-8"))

            # Collision auto-suffixes _2
            ok2, p2, _ = promote_to_memory("Acces Jonsbo", "other detail", target="knowledge", home=home)
            self.assertTrue(ok2)
            self.assertTrue(p2.endswith("knowledge/acces_jonsbo_2.md"))

            ok3, p3, _ = promote_to_memory(
                "Conventions git",
                "Push sur devel d'abord.",
                target="system_rule",
                trigger="always_on",
                home=home,
            )
            self.assertTrue(ok3)
            self.assertTrue(p3.endswith("config/rules/conventions_git.md"))
            self.assertIn("trigger: always_on", Path(p3).read_text(encoding="utf-8"))

            ok4, p4, _ = promote_to_memory(
                "Build app",
                "Run pytest.",
                target="project_rule",
                cwd=str(proj),
                trigger="model_decision",
                home=home,
            )
            self.assertTrue(ok4)
            self.assertTrue(p4.endswith(".agents/rules/build_app.md"))
            self.assertIn("trigger: model_decision", Path(p4).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
