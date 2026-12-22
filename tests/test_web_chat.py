"""Unit tests for Gemini Web (PWA) launcher detection and Task <-> Web context briefs."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from goomini.web_chat import (
    GEMINI_WEB_URL,
    build_task_to_web_brief,
    find_gemini_web_launcher,
    open_gemini_web,
    redact_obvious_secrets,
    wrap_web_to_task_context,
)


class TestWebChat(unittest.TestCase):
    def test_redact_obvious_secrets(self) -> None:
        raw = "API=AIzaSyA123456789012345678901234567890 tok=ghp_1234567890abcdef1234567890 Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"
        red = redact_obvious_secrets(raw)
        self.assertNotIn("AIzaSy", red)
        self.assertNotIn("ghp_", red)
        self.assertNotIn("eyJhbG", red)
        self.assertIn("[CLÉ API MASQUÉE]", red)
        self.assertIn("[TOKEN MASQUÉ]", red)

    def test_build_task_to_web_brief_excludes_noise_and_caps(self) -> None:
        msgs = [
            {"role": "user", "rawText": "Comment déployer ?", "toolCalls": [{"title": "secret cmd"}]},
            {"role": "assistant", "rawText": "Utilise `docker compose up`.", "thought": "internal reasoning", "toolCalls": [{"title": "ls /etc"}]},
            {"role": "user", "rawText": "Token test: sk-abcdefghijklmnopqrstuvwxyz12345"},
        ]
        brief = build_task_to_web_brief("Déploiement", msgs)
        self.assertIn("# Contexte depuis Goomini Task — Déploiement", brief)
        self.assertIn("Comment déployer ?", brief)
        self.assertIn("Utilise `docker compose up`.", brief)
        self.assertNotIn("secret cmd", brief)
        self.assertNotIn("internal reasoning", brief)
        self.assertNotIn("ls /etc", brief)
        self.assertNotIn("sk-abcdef", brief)
        self.assertIn("## Question / Prochaine action", brief)

    def test_wrap_web_to_task_context_quotes_as_external(self) -> None:
        wrapped = wrap_web_to_task_context("Ligne 1\n\nLigne 2")
        self.assertIn("référence externe à vérifier", wrapped)
        self.assertIn("> Ligne 1\n>\n> Ligne 2", wrapped)
        self.assertTrue(wrapped.endswith("Demande : "))
        self.assertEqual(wrap_web_to_task_context("   "), "")

    def test_launcher_prefers_pwa_then_native_then_flatpak_then_xdg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            apps = Path(tmp)
            (apps / "chrome-gemini.desktop").write_text("[Desktop Entry]\nName=Gemini\nExec=chrome --app=https://gemini.google.com/app\n", encoding="utf-8")
            with patch("shutil.which", side_effect=lambda x: f"/usr/bin/{x}" if x == "gtk-launch" else None):
                cmd = find_gemini_web_launcher(apps_dir=apps, flatpak_apps=set())
                self.assertEqual(cmd, ["gtk-launch", "chrome-gemini"])

        with tempfile.TemporaryDirectory() as empty_tmp:
            empty = Path(empty_tmp)
            with patch("shutil.which", side_effect=lambda x: "/usr/bin/chromium" if x == "chromium" else None):
                cmd = find_gemini_web_launcher(apps_dir=empty, flatpak_apps={"com.google.Chrome"})
                self.assertEqual(cmd, ["/usr/bin/chromium", f"--app={GEMINI_WEB_URL}"])

            with patch("shutil.which", return_value=None):
                cmd = find_gemini_web_launcher(apps_dir=empty, flatpak_apps={"com.google.Chrome"})
                self.assertEqual(cmd, ["flatpak", "run", "com.google.Chrome", f"--app={GEMINI_WEB_URL}"])

            with patch("shutil.which", side_effect=lambda x: "/usr/bin/xdg-open" if x == "xdg-open" else None):
                cmd = find_gemini_web_launcher(apps_dir=empty, flatpak_apps=set())
                self.assertEqual(cmd, ["xdg-open", GEMINI_WEB_URL])

    def test_open_gemini_web_focuses_existing_without_spawning(self) -> None:
        with (
            patch("goomini.web_chat.focus_gemini_web_window", return_value=True) as mock_focus,
            patch("subprocess.Popen") as mock_popen,
        ):
            ok, info = open_gemini_web()
            self.assertTrue(ok)
            self.assertEqual(info, "focused-existing")
            mock_focus.assert_called_once()
            mock_popen.assert_not_called()

    def test_open_gemini_web_spawns_when_no_existing_window(self) -> None:
        with (
            patch("goomini.web_chat.focus_gemini_web_window", return_value=False) as mock_focus,
            patch("goomini.web_chat._focus_gemini_via_gnome_or_wmctrl", return_value=False) as mock_gnome,
            patch("goomini.web_chat.find_gemini_web_launcher", return_value=["flatpak", "run", "com.google.Chrome", f"--app={GEMINI_WEB_URL}"]),
            patch("subprocess.Popen") as mock_popen,
        ):
            ok, _ = open_gemini_web()
            self.assertTrue(ok)
            mock_focus.assert_called_once()
            mock_gnome.assert_called_once()
            mock_popen.assert_called_once()

    def test_open_gemini_web_uses_gnome_or_wmctrl_fallback(self) -> None:
        with (
            patch("goomini.web_chat.focus_gemini_web_window", return_value=False),
            patch("goomini.web_chat._focus_gemini_via_gnome_or_wmctrl", return_value=True) as mock_gnome,
            patch("subprocess.Popen") as mock_popen,
        ):
            ok, info = open_gemini_web()
            self.assertTrue(ok)
            self.assertEqual(info, "focused-existing")
            mock_gnome.assert_called_once()
            mock_popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
