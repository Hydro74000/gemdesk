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

    def test_theme_mode_override_preserves_contrast(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dark_kde = Path(tmp) / "dark_kdeglobals"
            dark_kde.write_text(
                "[Colors:Window]\nBackgroundNormal=32,35,41\nForegroundNormal=239,240,241\nForegroundActive=61,174,233\n",
                encoding="utf-8",
            )
            # Forced light on a dark KDE system must NOT reuse dark ForegroundNormal white text
            light_pal = load_kde_palette(dark_kde, theme_mode="light")
            self.assertFalse(light_pal["isDark"])
            self.assertEqual(light_pal["mode"], "light")
            self.assertEqual(light_pal["card"], "#ffffff")
            self.assertEqual(light_pal["text"], "#232629")
            self.assertEqual(light_pal["accent"], "#3daee9")

            light_kde = Path(tmp) / "light_kdeglobals"
            light_kde.write_text(
                "[Colors:Window]\nBackgroundNormal=239,240,241\nForegroundNormal=35,38,41\n",
                encoding="utf-8",
            )
            dark_pal = load_kde_palette(light_kde, theme_mode="dark")
            self.assertTrue(dark_pal["isDark"])
            self.assertEqual(dark_pal["mode"], "dark")
            self.assertEqual(dark_pal["card"], "#161a22")
            self.assertEqual(dark_pal["text"], "#e6edf3")

    def test_window_state_and_zoom_bounds_validation(self) -> None:
        s = Settings.from_dict({
            "theme_mode": "invalid",
            "ui_zoom": 999,
            "font_size": 2,
            "window_width": 200,
            "window_height": 100,
            "window_x": "bad",
            "window_y": 120,
            "window_maximized": True,
            "hud_expanded_width": 100,
            "hud_expanded_height": 900,
            "sidebar_collapsed": True,
        })
        self.assertEqual(s.theme_mode, "auto")
        self.assertEqual(s.ui_zoom, 150)
        self.assertEqual(s.font_size, 10)
        self.assertEqual(s.window_width, 820)
        self.assertEqual(s.window_height, 540)
        self.assertIsNone(s.window_x)
        self.assertEqual(s.window_y, 120)
        self.assertTrue(s.window_maximized)
        self.assertEqual(s.hud_expanded_width, 520)
        self.assertEqual(s.hud_expanded_height, 900)
        self.assertTrue(s.sidebar_collapsed)

    def test_controller_persists_theme_zoom_and_window_state(self) -> None:
        import os
        import sys
        from unittest import mock
        from PySide6.QtCore import QCoreApplication
        from goomini.controller import GoominiController

        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False):
                ctrl = GoominiController(Settings())
                ctrl._messages_model.append_message("assistant", "Hello `code`")
                old_html = ctrl._messages_model.data(
                    ctrl._messages_model.index(0, 0),
                    ctrl._messages_model.HtmlRole,
                )

                ctrl.setThemeMode("light")
                self.assertEqual(ctrl.themeMode, "light")
                self.assertFalse(ctrl.theme["isDark"])
                new_html = ctrl._messages_model.data(
                    ctrl._messages_model.index(0, 0),
                    ctrl._messages_model.HtmlRole,
                )
                self.assertNotEqual(old_html, new_html)

                ctrl.cycleThemeMode()
                self.assertEqual(ctrl.themeMode, "dark")
                ctrl.setUiZoom(125)
                self.assertEqual(ctrl.uiZoom, 125)
                self.assertAlmostEqual(ctrl.uiScale, 1.25)
                ctrl.adjustUiZoom(-10)
                self.assertEqual(ctrl.uiZoom, 115)
                ctrl.saveWindowState(100, 80, 1280, 840, False)
                ctrl.saveHudState(820, 680)
                ctrl.updateSettings({"sidebar_collapsed": True})

                reloaded = load_settings()
                self.assertEqual(reloaded.theme_mode, "dark")
                self.assertEqual(reloaded.ui_zoom, 115)
                self.assertEqual(reloaded.window_x, 100)
                self.assertEqual(reloaded.window_y, 80)
                self.assertEqual(reloaded.window_width, 1280)
                self.assertEqual(reloaded.window_height, 840)
                self.assertFalse(reloaded.window_maximized)
                self.assertEqual(reloaded.hud_expanded_width, 820)
                self.assertEqual(reloaded.hud_expanded_height, 680)
                self.assertTrue(reloaded.sidebar_collapsed)


if __name__ == "__main__":
    unittest.main()
