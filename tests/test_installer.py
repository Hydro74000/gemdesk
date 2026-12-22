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
            # 8 cross-desktop artifacts (incl. dictate & dictate-edit) + 3 Nautilus scripts
            self.assertEqual(len(st["missing"]), 11)
            self.assertFalse(any("KRunner" in m or "Dolphin" in m or "Plasmoid" in m for m in st["missing"]))
            self.assertTrue(any("Nautilus" in m for m in st["missing"]))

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
            # Nautilus scripts installed & executable
            nautilus_dir = root / "share" / "nautilus" / "scripts" / "Goomini"
            self.assertTrue((nautilus_dir / "Envoyer vers Goomini").exists())
            self.assertTrue(os.access(nautilus_dir / "Envoyer vers Goomini", os.X_OK))
            self.assertTrue((nautilus_dir / "Analyser avec Goomini").exists())
            self.assertTrue((nautilus_dir / "Ouvrir comme projet Goomini").exists())

    def test_gnome_custom_keybindings_merge_and_register(self) -> None:
        from goomini.installer import (
            GNOME_KB_HUD_NEW_PATH,
            GNOME_KB_HUD_PATH,
            format_gsettings_str_list,
            merge_custom_keybindings,
            parse_gsettings_str_list,
            register_gnome_keybindings,
            remove_custom_keybindings,
        )

        self.assertEqual(parse_gsettings_str_list("@as []"), [])
        self.assertEqual(parse_gsettings_str_list("['/a/custom0/']"), ["/a/custom0/"])
        merged = merge_custom_keybindings("['/a/custom0/']", [GNOME_KB_HUD_PATH, GNOME_KB_HUD_NEW_PATH, GNOME_KB_HUD_PATH])
        self.assertEqual(merged, ["/a/custom0/", GNOME_KB_HUD_PATH, GNOME_KB_HUD_NEW_PATH])
        self.assertEqual(remove_custom_keybindings(format_gsettings_str_list(merged), [GNOME_KB_HUD_PATH, GNOME_KB_HUD_NEW_PATH]), ["/a/custom0/"])

        fake_calls: list[list[str]] = []

        def fake_run(cmd, **kwargs):
            fake_calls.append(cmd)
            res = mock.MagicMock()
            res.returncode = 0
            res.stdout = "['/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom0/']\n"
            res.stderr = ""
            return res

        with (
            mock.patch("goomini.installer.shutil.which", return_value="/usr/bin/gsettings"),
            mock.patch("goomini.installer.subprocess.run", side_effect=fake_run),
        ):
            ok, _msg = register_gnome_keybindings(Path("/home/user/.local/bin/goomini"))
            self.assertTrue(ok)
            self.assertTrue(any("<Super><Shift>g" in c for c in fake_calls))
            self.assertTrue(any("<Super><Control>g" in c for c in fake_calls))
            self.assertTrue(any("<Super><Alt>d" in c for c in fake_calls))
            self.assertTrue(any("<Super><Alt>e" in c for c in fake_calls))
            final_cmd = fake_calls[-1]
            self.assertEqual(final_cmd[2], "org.gnome.settings-daemon.plugins.media-keys")
            self.assertIn("custom0", final_cmd[4])
            self.assertIn("goomini-hud", final_cmd[4])
            self.assertIn("goomini-hud-new", final_cmd[4])
            self.assertIn("goomini-dictate", final_cmd[4])
            self.assertIn("goomini-dictate-edit", final_cmd[4])


if __name__ == "__main__":
    unittest.main()
