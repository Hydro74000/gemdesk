"""Unit tests for KRunner matching logic and ACP attachment encoding."""

from __future__ import annotations

import base64
import tempfile
import unittest
from pathlib import Path

from gemdesk.dbus_service import match_krunner_query
from gemdesk.desktop_helpers import encode_file_to_acp_block


class TestKRunnerAndDesktop(unittest.TestCase):
    def test_krunner_keyword_actions(self) -> None:
        matches = match_krunner_query("gem", [], prefix="gem")
        ids = [m[0] for m in matches]
        self.assertIn("action:show", ids)
        self.assertIn("action:hud", ids)
        self.assertIn("action:hud-new", ids)

    def test_krunner_ask_trigger(self) -> None:
        matches = match_krunner_query("gem explique wayland", [], prefix="gem")
        self.assertEqual(len(matches), 2)
        self.assertEqual(matches[0][0], "ask:explique wayland")
        self.assertEqual(matches[1][0], "hud:explique wayland")

    def test_krunner_conversation_fuzzy(self) -> None:
        convs = [
            {"id": "111", "title": "Refactoriser KDE Widget", "cwd": "/tmp"},
            {"id": "222", "title": "Autre sujet", "cwd": "/tmp"},
        ]
        matches = match_krunner_query("widget", convs, prefix="gem")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0][0], "conv:111")

    def test_encode_text_image_audio(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            txt = Path(tmp) / "note.md"
            txt.write_text("# Hello", encoding="utf-8")
            blk = encode_file_to_acp_block(str(txt))
            self.assertEqual(blk["type"], "resource")
            self.assertEqual(blk["resource"]["text"], "# Hello")

            img = Path(tmp) / "pic.png"
            raw_img = b"\x89PNG\r\n\x1a\nfake"
            img.write_bytes(raw_img)
            blk_img = encode_file_to_acp_block(str(img))
            self.assertEqual(blk_img["type"], "image")
            self.assertEqual(blk_img["mimeType"], "image/png")
            self.assertEqual(base64.b64decode(blk_img["data"]), raw_img)

            aud = Path(tmp) / "voice.wav"
            raw_aud = b"RIFFfakewav"
            aud.write_bytes(raw_aud)
            blk_aud = encode_file_to_acp_block(str(aud))
            self.assertEqual(blk_aud["type"], "audio")
            self.assertEqual(blk_aud["mimeType"], "audio/wav")

            blk_missing = encode_file_to_acp_block(str(Path(tmp) / "nope.txt"))
            self.assertEqual(blk_missing["type"], "text")


if __name__ == "__main__":
    unittest.main()
