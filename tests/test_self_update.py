"""Unit tests for AppImage self-update detection and version comparison."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from gemdesk.self_update import appimage_fingerprint, is_newer_version, parse_version_tuple


class TestSelfUpdate(unittest.TestCase):
    def test_version_comparison(self) -> None:
        self.assertEqual(parse_version_tuple("v0.2.0-devel.abc1234"), (0, 2, 0))
        self.assertTrue(is_newer_version("0.2.0", "0.1.1"))
        self.assertTrue(is_newer_version("1.0.0", "0.9.9"))
        self.assertFalse(is_newer_version("0.1.1", "0.1.1"))
        self.assertFalse(is_newer_version("0.1.0", "0.2.0"))
        self.assertFalse(is_newer_version("bad", "0.1.0"))

    def test_fingerprint_changes_on_atomic_replace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "Gemdesk.AppImage"
            app.write_bytes(b"old-binary")
            fp1 = appimage_fingerprint(app)
            self.assertIsNotNone(fp1)

            replacement = Path(tmp) / "Gemdesk.AppImage.new"
            replacement.write_bytes(b"new-binary-updated")
            replacement.replace(app)
            fp2 = appimage_fingerprint(app)
            self.assertIsNotNone(fp2)
            self.assertNotEqual(fp1, fp2)


if __name__ == "__main__":
    unittest.main()
