"""Unit tests for config persistence and KDE palette loading."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from goomini.config import Settings, add_recent_project, detect_desktop_environment, load_kde_palette, load_settings, save_settings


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

    def test_detect_desktop_and_portal_theme_fallback(self) -> None:
        import os
        from unittest import mock

        with mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "GNOME", "DESKTOP_SESSION": "gnome"}, clear=False):
            self.assertEqual(detect_desktop_environment(), "gnome")
        with mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "KDE", "DESKTOP_SESSION": "plasma"}, clear=False):
            self.assertEqual(detect_desktop_environment(), "kde")
        with mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "sway", "DESKTOP_SESSION": "sway"}, clear=False):
            self.assertEqual(detect_desktop_environment(), "other")

        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "no_kdeglobals"
            with mock.patch("goomini.config.detect_portal_prefers_dark", return_value=False):
                pal = load_kde_palette(missing)
                self.assertFalse(pal["isDark"])
            with mock.patch("goomini.config.detect_portal_prefers_dark", return_value=True):
                pal = load_kde_palette(missing)
                self.assertTrue(pal["isDark"])
                self.assertEqual(pal["card"], "#161a22")

    def test_legacy_gemdesk_settings_auto_migrated(self) -> None:
        import os
        from unittest import mock

        with tempfile.TemporaryDirectory() as tmp:
            cfg_home = Path(tmp)
            legacy_dir = cfg_home / "gemdesk"
            legacy_dir.mkdir(parents=True)
            (legacy_dir / "settings.json").write_text('{"default_model": "gemini-helium", "sidebar_collapsed": true}\n', encoding="utf-8")

            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(cfg_home)}, clear=False):
                loaded = load_settings()
                self.assertEqual(loaded.default_model, "gemini-helium")
                self.assertTrue(loaded.sidebar_collapsed)
                migrated = cfg_home / "goomini" / "settings.json"
                self.assertTrue(migrated.exists())


if __name__ == "__main__":
    unittest.main()
