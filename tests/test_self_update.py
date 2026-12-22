"""Unit tests for AppImage self-update detection, GitHub release parsing, and version comparison."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from goomini.self_update import (
    appimage_fingerprint,
    build_ssl_context,
    detect_channel,
    extract_asset_version,
    file_sha256,
    is_newer_version,
    is_release_update_available,
    parse_github_release,
    parse_sha256_text,
    parse_version_tuple,
    resolve_ca_bundle,
)


class TestSelfUpdate(unittest.TestCase):
    def test_version_comparison(self) -> None:
        self.assertEqual(parse_version_tuple("v0.2.0-devel.abc1234"), (0, 2, 0))
        self.assertTrue(is_newer_version("0.2.0", "0.1.1"))
        self.assertTrue(is_newer_version("1.0.0", "0.9.9"))
        self.assertFalse(is_newer_version("0.1.1", "0.1.1"))
        self.assertFalse(is_newer_version("0.1.0", "0.2.0"))
        self.assertFalse(is_newer_version("bad", "0.1.0"))

    def test_channel_detection(self) -> None:
        self.assertEqual(detect_channel("stable", "0.2.0-devel.abc", ""), "stable")
        self.assertEqual(detect_channel("unstable", "0.1.1", ""), "unstable")
        self.assertEqual(detect_channel("auto", "0.2.0", "Goomini-0.2.0-devel.abc-unstable-x86_64.AppImage"), "unstable")
        self.assertEqual(detect_channel("auto", "0.1.1", "Goomini-0.1.1-stable-x86_64.AppImage"), "stable")

    def test_parse_github_release_and_availability(self) -> None:
        payload = {
            "tag_name": "unstable",
            "html_url": "https://github.com/Hydro74000/goomini/releases/tag/unstable",
            "body": "notes",
            "assets": [
                {
                    "name": "Goomini-0.2.0-devel.a798b72-unstable-x86_64.AppImage",
                    "browser_download_url": "https://example.com/app.AppImage",
                    "digest": "sha256:" + "a" * 64,
                },
                {
                    "name": "Goomini-0.2.0-devel.a798b72-unstable-x86_64.AppImage.sha256",
                    "browser_download_url": "https://example.com/app.AppImage.sha256",
                },
            ],
        }
        rel = parse_github_release(payload, "unstable")
        self.assertIsNotNone(rel)
        assert rel is not None
        self.assertEqual(rel.version, "0.2.0-devel.a798b72")
        self.assertEqual(rel.asset_digest, "a" * 64)
        self.assertEqual(extract_asset_version(rel.asset_name), "0.2.0-devel.a798b72")
        self.assertEqual(extract_asset_version("Goomini-0.2.0-devel.a798b72-x86_64.AppImage"), "0.2.0-devel.a798b72")
        self.assertEqual(extract_asset_version("Goomini-0.2.0-x86_64.AppImage"), "0.2.0")

        self.assertFalse(is_release_update_available(rel, "0.2.0", current_digest="a" * 64))
        self.assertTrue(is_release_update_available(rel, "0.2.0", current_digest="b" * 64))

    def test_parse_sha256_and_file_sha256(self) -> None:
        raw = b"hello goomini"
        expected = hashlib.sha256(raw).hexdigest()
        self.assertEqual(parse_sha256_text(f"{expected}  Goomini.AppImage\n"), expected)
        self.assertEqual(parse_sha256_text("invalid"), "")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test.bin"
            p.write_bytes(raw)
            self.assertEqual(file_sha256(p), expected)

    def test_fingerprint_changes_on_atomic_replace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "Goomini.AppImage"
            app.write_bytes(b"old-binary")
            fp1 = appimage_fingerprint(app)
            self.assertIsNotNone(fp1)

            replacement = Path(tmp) / "Goomini.AppImage.new"
            replacement.write_bytes(b"new-binary-updated")
            replacement.replace(app)
            fp2 = appimage_fingerprint(app)
            self.assertIsNotNone(fp2)
            self.assertNotEqual(fp1, fp2)

    def test_resolve_ca_bundle_and_ssl_context(self) -> None:
        ca = resolve_ca_bundle()
        self.assertIsNotNone(ca)
        assert ca is not None
        self.assertTrue(Path(ca).is_file())
        ctx = build_ssl_context()
        self.assertIsNotNone(ctx)


if __name__ == "__main__":
    unittest.main()
