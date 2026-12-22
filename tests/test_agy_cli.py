"""Unit tests for agy CLI output parsers."""

from __future__ import annotations

import json
import unittest

from goomini.agy_cli import (
    parse_auth_status,
    parse_conversations_output,
    parse_models_output,
    parse_usage_json,
    rename_conversation,
    run_agy_update,
)


class TestAgyCli(unittest.TestCase):
    def test_parse_usage_json(self) -> None:
        sample = json.dumps(
            {
                "status": "SUCCESS",
                "response": "Gemini Models\tWeekly\t87%",
                "command": {
                    "name": "usage",
                    "data": {
                        "groups": [
                            {
                                "name": "Gemini Models",
                                "buckets": [
                                    {"id": "gemini-weekly", "name": "Weekly", "window": "weekly", "remaining_fraction": 0.865},
                                    {"id": "gemini-5h", "name": "5h", "window": "5h", "remaining_fraction": 0.939},
                                ],
                            },
                            {
                                "name": "Claude and GPT models",
                                "buckets": [
                                    {"id": "3p-5h", "name": "5h", "window": "5h", "remaining_fraction": 1.0},
                                ],
                            },
                        ]
                    },
                },
            }
        )
        report = parse_usage_json(sample)
        self.assertEqual(report.error, "")
        self.assertEqual(len(report.groups), 2)
        self.assertEqual(report.primary_5h_percent(), 94)
        self.assertEqual(report.primary_weekly_percent(), 86 if round(0.865 * 100) == 86 else 87)

    def test_parse_usage_invalid(self) -> None:
        self.assertTrue(parse_usage_json("").error)
        self.assertTrue(parse_usage_json("{bad").error)

    def test_parse_models_output(self) -> None:
        sample = "Fetching available models...\ngemini-4-neon-high\tGemini Neon (High)\nclaude-sonnet-5-5-medium\tClaude Sonnet 5.5 (Medium)\n"
        models = parse_models_output(sample)
        self.assertEqual(len(models), 2)
        self.assertEqual(models[0]["id"], "gemini-4-neon-high")
        self.assertEqual(models[1]["name"], "Claude Sonnet 5.5 (Medium)")

    def test_parse_conversations_output(self) -> None:
        sample = (
            "Saved conversations: 2\n"
            "ID SIZE MODIFIED STATUS TITLE\n"
            "bce6c84a-3dc0-4120-af97-8c0e9220e049  1.1 MB  2026-07-18 20:04  idle  French Subtitle Translation Task\n"
            "6378a4c6-6c56-49d2-a890-3dedcfef50b4  792.0 KB  2026-07-18 20:05  running  Demo App\n"
        )
        convs = parse_conversations_output(sample)
        self.assertEqual(len(convs), 2)
        self.assertEqual(convs[0]["title"], "French Subtitle Translation Task")
        self.assertEqual(convs[1]["status"], "running")

    def test_run_agy_update_streams_output(self) -> None:
        import stat
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "agy"
            fake.write_text("#!/usr/bin/env bash\necho 'Checking...'\necho 'Already up to date'\n", encoding="utf-8")
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            seen: list[str] = []
            ok, out = run_agy_update(str(fake), timeout=5.0, on_line=seen.append)
            self.assertTrue(ok)
            self.assertEqual(seen, ["Checking...", "Already up to date"])
            self.assertIn("Already up to date", out)

    def test_parse_auth_status(self) -> None:
        ok, email, _ = parse_auth_status("Signed in as alice@example.com (Google OAuth).", 0)
        self.assertTrue(ok)
        self.assertEqual(email, "alice@example.com")

        ok2, email2, _ = parse_auth_status("Not signed in.", 1)
        self.assertFalse(ok2)
        self.assertEqual(email2, "")

    def test_rename_conversation_pbtxt(self) -> None:
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            ann_dir = Path(tmp)
            sid = "18b154d9-f7d3-426e-a1bc-baf631b40d2e"
            p = ann_dir / f"{sid}.pbtxt"
            p.write_text('title:"Old Title"\npinned:true\n', encoding="utf-8")

            ok, title = rename_conversation(sid, 'Mon "Nouveau" Titre', annotations_dir=ann_dir)
            self.assertTrue(ok)
            self.assertEqual(title, 'Mon "Nouveau" Titre')
            content = p.read_text(encoding="utf-8")
            self.assertIn('title:"Mon \\"Nouveau\\" Titre"', content)
            self.assertIn("pinned:true", content)

            # Reject path traversal and empty titles
            ok_bad, _ = rename_conversation("../evil", "Title", annotations_dir=ann_dir)
            self.assertFalse(ok_bad)
            ok_empty, _ = rename_conversation(sid, "   ", annotations_dir=ann_dir)
            self.assertFalse(ok_empty)


if __name__ == "__main__":
    unittest.main()
