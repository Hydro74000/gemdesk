"""Unit tests for Quick Write voice dictation (Gemini default, Whisper opt-in)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from goomini.__main__ import build_parser
from goomini.config import Settings, load_settings, save_settings
from goomini.dictation import (
    build_cleanup_prompt,
    build_dictation_prompt,
    clean_transcript_output,
    copy_and_paste_text,
    detect_injection_backend,
    detect_whisper_backend,
    transcribe_with_whisper,
    whisper_model_path,
)


class TestDictationHelpers(unittest.TestCase):
    def test_prompt_building_modes(self) -> None:
        p_clean = build_dictation_prompt(cleanup=True, language="fr")
        self.assertIn("fr", p_clean)
        self.assertIn("hésitations", p_clean)
        self.assertIn("EXCLUSIVEMENT", p_clean)

        p_raw = build_dictation_prompt(cleanup=False, language="auto")
        self.assertIn("mot pour mot", p_raw)
        self.assertNotIn("supprime les hésitations", p_raw)

        p_edit = build_dictation_prompt(cleanup=True, language="en", edit_selection="Hello world")
        self.assertIn("Hello world", p_edit)
        self.assertIn("instruction vocale", p_edit)

        p_polish = build_cleanup_prompt("euh salut test", language="fr")
        self.assertIn("euh salut test", p_polish)

    def test_clean_transcript_output(self) -> None:
        self.assertEqual(clean_transcript_output("  Bonjour le monde.  "), "Bonjour le monde.")
        self.assertEqual(clean_transcript_output("```text\nSalut !\n```"), "Salut !")
        self.assertEqual(clean_transcript_output('"Bonjour"'), "Bonjour")
        self.assertEqual(clean_transcript_output("« Bonjour »"), "Bonjour")
        self.assertEqual(clean_transcript_output('Il dit "oui" et "non"'), 'Il dit "oui" et "non"')
        self.assertEqual(clean_transcript_output(""), "")

    def test_settings_dictation_defaults_and_validation(self) -> None:
        s = Settings()
        self.assertEqual(s.dictation_backend, "gemini")
        self.assertTrue(s.dictation_cleanup)
        self.assertTrue(s.dictation_auto_paste)
        self.assertEqual(s.whisper_model, "base")

        s2 = Settings.from_dict({"dictation_backend": "invalid", "whisper_model": "", "dictation_language": ""})
        self.assertEqual(s2.dictation_backend, "gemini")
        self.assertEqual(s2.whisper_model, "base")
        self.assertEqual(s2.dictation_language, "auto")

        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "settings.json"
            s3 = Settings(dictation_backend="whisper", whisper_model="small", dictation_cleanup=False)
            save_settings(s3, cfg)
            loaded = load_settings(cfg)
            self.assertEqual(loaded.dictation_backend, "whisper")
            self.assertEqual(loaded.whisper_model, "small")
            self.assertFalse(loaded.dictation_cleanup)

    def test_whisper_model_path_and_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tmp}, clear=False):
                self.assertEqual(whisper_model_path("small").name, "ggml-small.bin")
                self.assertEqual(whisper_model_path("/opt/models/custom.bin"), Path("/opt/models/custom.bin"))

                fake_bin = Path(tmp) / "whisper-cli"
                fake_bin.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                fake_bin.chmod(0o755)
                info = detect_whisper_backend(str(fake_bin))
                self.assertTrue(info["available"])
                self.assertEqual(info["kind"], "whisper-cli")

                with mock.patch("goomini.dictation.shutil.which", return_value=None):
                    missing = detect_whisper_backend("")
                    self.assertFalse(missing["available"])
                    self.assertEqual(missing["kind"], "none")

    def test_transcribe_with_whisper_missing_reports_clean_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "sample.wav"
            wav.write_bytes(b"RIFF" + b"\x00" * 64)
            with mock.patch("goomini.dictation.detect_whisper_backend", return_value={"available": False, "kind": "none", "path": "", "models": []}):
                ok, text, err = transcribe_with_whisper(str(wav))
                self.assertFalse(ok)
                self.assertEqual(text, "")
                self.assertIn("Whisper", err)

    def test_injection_detection_and_copy_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sock = Path(tmp) / ".ydotool_socket"
            sock.write_text("", encoding="utf-8")
            with mock.patch.dict(os.environ, {"WAYLAND_DISPLAY": "wayland-0", "YDOTOOL_SOCKET": str(sock)}, clear=False):
                with mock.patch("goomini.dictation.shutil.which", side_effect=lambda name: "/usr/bin/ydotool" if name == "ydotool" else None):
                    info = detect_injection_backend()
                    self.assertTrue(info["available"])
                    self.assertEqual(info["tool"], "ydotool")

            with mock.patch.dict(os.environ, {"WAYLAND_DISPLAY": "wayland-0", "YDOTOOL_SOCKET": "", "XDG_RUNTIME_DIR": tmp}, clear=False):
                sock.unlink()
                with mock.patch("goomini.dictation.shutil.which", side_effect=lambda name: "/usr/bin/ydotool" if name == "ydotool" else None):
                    info = detect_injection_backend()
                    self.assertFalse(info["available"])
                    self.assertEqual(info["tool"], "ydotool-no-daemon")

        with mock.patch("goomini.dictation._write_clipboard", return_value=True), \
             mock.patch("goomini.dictation.simulate_paste", return_value=(False, "clipboard-only", "no tool")):
            res = copy_and_paste_text("Salut", auto_paste=True)
            self.assertTrue(res["copied"])
            self.assertFalse(res["pasted"])

    def test_cli_dictate_flags(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["--dictate"])
        self.assertTrue(args.dictate)
        self.assertFalse(args.dictate_edit)
        args2 = parser.parse_args(["--dictate-edit"])
        self.assertTrue(args2.dictate_edit)

    def test_controller_intercepts_ephemeral_dictation_updates_and_permissions(self) -> None:
        from PySide6.QtCore import QCoreApplication
        from goomini.controller import GoominiController

        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False):
                ctrl = GoominiController(Settings())
                emitted_updates: list[str] = []
                emitted_perms: list[object] = []
                ctrl._acpUpdateReceived.connect(lambda sid, _u: emitted_updates.append(sid))
                ctrl._acpPermissionReceived.connect(lambda rid, _p: emitted_perms.append(rid))

                with ctrl._dictation_lock:
                    ctrl._dictation_buffers["ephem-1"] = []

                ctrl._on_acp_update_raw("ephem-1", {"sessionUpdate": "agent_message_chunk", "content": {"text": "Bon"}})
                ctrl._on_acp_update_raw("ephem-1", {"sessionUpdate": "agent_message_chunk", "content": {"text": "jour"}})
                ctrl._on_acp_update_raw("normal-1", {"sessionUpdate": "agent_message_chunk", "content": {"text": "Hi"}})

                self.assertEqual("".join(ctrl._dictation_buffers["ephem-1"]), "Bonjour")
                self.assertEqual(emitted_updates, ["normal-1"])

                with mock.patch.object(ctrl._acp, "reply_permission") as mock_reply:
                    ctrl._on_acp_permission_raw(99, {"sessionId": "ephem-1"})
                    mock_reply.assert_called_once_with(99, None)
                    self.assertEqual(emitted_perms, [])


if __name__ == "__main__":
    unittest.main()
