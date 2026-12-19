"""Unit tests for config persistence and KDE palette loading."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from gemdesk.config import Settings, add_recent_project, load_kde_palette, load_settings, save_settings


class TestConfig(unittest.TestCase):
    def test_settings_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "settings.json"
            s = Settings(default_model="gemini-helium", sandbox=True, krunner_prefix="ai")
            add_recent_project(s, tmp)
            add_recent_project(s, tmp)  # dedup
            save_settings(s, p)

            loaded = load_settings(p)
            self.assertEqual(loaded.default_model, "gemini-helium")
            self.assertEqual(loaded.default_mode, "auto")
            self.assertTrue(loaded.sandbox)
            self.assertEqual(loaded.krunner_prefix, "ai")
            self.assertEqual(len(loaded.recent_projects), 1)

    def test_kde_palette_dark(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            kdeglobals = Path(tmp) / "kdeglobals"
            kdeglobals.write_text(
                "[Colors:Window]\nBackgroundNormal=36,39,44\nForegroundActive=61,174,233\n",
                encoding="utf-8",
            )
            pal = load_kde_palette(kdeglobals)
            self.assertTrue(pal["isDark"])
            self.assertEqual(pal["windowBg"], "#11141a")
            self.assertEqual(pal["card"], "#161a22")
            self.assertEqual(pal["codeBg"], "#242a36")
            self.assertEqual(pal["accent"], "#3daee9")

    def test_kde_palette_light(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            kdeglobals = Path(tmp) / "kdeglobals"
            kdeglobals.write_text("[Colors:Window]\nBackgroundNormal=239,240,241\n", encoding="utf-8")
            pal = load_kde_palette(kdeglobals)
            self.assertFalse(pal["isDark"])
            self.assertEqual(pal["windowBg"], "#eff0f1")


if __name__ == "__main__":
    unittest.main()
