"""Unit tests for the user-local KDE integration checker and installer."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from goomini.config import project_root
from goomini.installer import check_integrations_status, install_integrations


class TestInstaller(unittest.TestCase):
    def test_check_missing_when_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            st = check_integrations_status(
                data_home=root / "share",
                config_home=root / "config",
                bin_dir=root / "bin",
                desktop="kde",
            )
            self.assertFalse(st["installed"])
            self.assertGreaterEqual(len(st["missing"]), 9)

    def test_install_and_verify_complete(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "share"
            cfg = root / "config"
            bdir = root / "bin"

            with mock.patch.dict(os.environ, {"APPIMAGE": ""}, clear=False):
                ok, msg = install_integrations(
                    source_root=project_root(),
                    data_home=data,
                    config_home=cfg,
                    bin_dir=bdir,
                    run_system_tools=False,
                )
            self.assertTrue(ok, msg)

            st = check_integrations_status(data_home=data, config_home=cfg, bin_dir=bdir)
            self.assertTrue(st["installed"])
            self.assertEqual(st["missing"], [])
            self.assertTrue((bdir / "goomini").is_symlink())
            self.assertTrue((data / "applications" / "org.goomini.hud-new.desktop").exists())

    def test_install_from_appimage_uses_real_appimage_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_appimage = root / "Goomini.AppImage"
            fake_appimage.write_text("#!/bin/sh\n", encoding="utf-8")
            fake_appimage.chmod(0o755)

            with mock.patch.dict(os.environ, {"APPIMAGE": str(fake_appimage)}, clear=False):
                ok, msg = install_integrations(
                    source_root=project_root(),
                    data_home=root / "share",
                    config_home=root / "config",
                    bin_dir=root / "bin",
                    run_system_tools=False,
                )
            self.assertTrue(ok, msg)
            target = os.readlink(root / "bin" / "goomini")
            self.assertEqual(target, str(fake_appimage.resolve()))
            self.assertNotIn("/tmp/.mount_", target)

    def test_detects_stale_appimage_mount_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "share"
            cfg = root / "config"
            bdir = root / "bin"
            install_integrations(
                source_root=project_root(),
                data_home=data,
                config_home=cfg,
                bin_dir=bdir,
                run_system_tools=False,
            )
            launcher = bdir / "goomini"
            launcher.unlink()
            launcher.symlink_to("/tmp/.mount_GoominiFake/usr/bin/goomini")

            st = check_integrations_status(data_home=data, config_home=cfg, bin_dir=bdir)
            self.assertFalse(st["installed"])
            self.assertTrue(st["staleLauncher"])

    def test_gnome_checks_only_cross_desktop_items(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            st = check_integrations_status(
                data_home=root / "share",
                config_home=root / "config",
                bin_dir=root / "bin",
                desktop="gnome",
            )
            self.assertFalse(st["installed"])
            self.assertEqual(st["desktop"], "gnome")
            self.assertEqual(len(st["missing"]), 6)
            self.assertFalse(any("KRunner" in m or "Dolphin" in m or "Plasmoid" in m for m in st["missing"]))

            ok, msg = install_integrations(
                source_root=project_root(),
                data_home=root / "share",
                config_home=root / "config",
                bin_dir=root / "bin",
                run_system_tools=False,
                desktop="gnome",
            )
            self.assertTrue(ok, msg)
            st2 = check_integrations_status(
                data_home=root / "share",
                config_home=root / "config",
                bin_dir=root / "bin",
                desktop="gnome",
            )
            self.assertTrue(st2["installed"])
            # GNOME install must not clutter KDE-specific directories
            self.assertFalse((root / "share" / "krunner").exists())
            self.assertFalse((root / "share" / "kio").exists())
            self.assertFalse((root / "share" / "plasma").exists())


if __name__ == "__main__":
    unittest.main()
