"""Integrity and behavior tests for ID-based multi-language i18n support."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from goomini.i18n import (
    SUPPORTED_LANGUAGES,
    I18n,
    detect_system_language,
    extract_placeholders,
    i18n_dir,
    load_catalog,
    normalize_language_code,
    validate_language_setting,
)


class TestI18n(unittest.TestCase):
    def test_all_eight_language_files_exist_with_full_key_and_placeholder_parity(self) -> None:
        self.assertEqual(SUPPORTED_LANGUAGES, ("fr", "en", "de", "nl", "es", "pt", "ja", "zh-TW"))
        root = i18n_dir()
        catalogs: dict[str, dict[str, str]] = {}
        for code in SUPPORTED_LANGUAGES:
            path = root / f"{code}.json"
            self.assertTrue(path.is_file(), f"Missing locale file: {path}")
            raw = json.loads(path.read_text(encoding="utf-8"))
            self.assertIsInstance(raw, dict)
            self.assertIn("_meta", raw)
            self.assertEqual(raw["_meta"]["code"], code)
            cat = load_catalog(code)
            self.assertGreater(len(cat), 100)
            catalogs[code] = cat

        ref_keys = set(catalogs["fr"].keys())
        for code, cat in catalogs.items():
            missing = ref_keys - set(cat.keys())
            extra = set(cat.keys()) - ref_keys
            self.assertEqual(missing, set(), f"Missing keys in {code}.json: {sorted(missing)}")
            self.assertEqual(extra, set(), f"Extra orphan keys in {code}.json: {sorted(extra)}")
            for key, value in cat.items():
                self.assertTrue(value.strip(), f"Empty translation for {code}:{key}")
                ref_ph = extract_placeholders(catalogs["fr"][key])
                cur_ph = extract_placeholders(value)
                self.assertEqual(
                    cur_ph,
                    ref_ph,
                    f"Placeholder mismatch in {code}:{key} (expected {ref_ph}, got {cur_ph})",
                )

    def test_all_qml_and_python_i18n_keys_exist_in_catalog(self) -> None:
        cat = load_catalog("fr")
        root = Path(__file__).resolve().parent.parent / "goomini"
        qml_key_re = re.compile(r'backend\.i18n\["([^"]+)"\]')
        py_key_re = re.compile(r'\btr\("([a-z0-9_]+\.[a-z0-9_]+)"')

        missing: list[str] = []
        for qml in sorted((root / "qml").glob("*.qml")):
            for key in qml_key_re.findall(qml.read_text(encoding="utf-8")):
                if key not in cat:
                    missing.append(f"{qml.name}:{key}")
        for py in sorted(root.glob("*.py")):
            for key in py_key_re.findall(py.read_text(encoding="utf-8")):
                if key not in cat:
                    missing.append(f"{py.name}:{key}")
        self.assertEqual(missing, [], f"Referenced i18n keys missing from catalog: {missing}")

    def test_locale_normalization_and_system_detection(self) -> None:
        self.assertEqual(normalize_language_code("fr_FR.UTF-8"), "fr")
        self.assertEqual(normalize_language_code("en_US.UTF-8"), "en")
        self.assertEqual(normalize_language_code("de_DE"), "de")
        self.assertEqual(normalize_language_code("nl_NL"), "nl")
        self.assertEqual(normalize_language_code("es_MX"), "es")
        self.assertEqual(normalize_language_code("pt_BR"), "pt")
        self.assertEqual(normalize_language_code("ja_JP.UTF-8"), "ja")
        self.assertEqual(normalize_language_code("zh_TW.UTF-8"), "zh-TW")
        self.assertEqual(normalize_language_code("zh-Hant-HK"), "zh-TW")
        self.assertEqual(normalize_language_code("C"), None)
        self.assertEqual(normalize_language_code("it_IT"), None)

        with mock.patch.dict(os.environ, {"LC_ALL": "ja_JP.UTF-8", "LANG": "fr_FR.UTF-8"}, clear=False):
            self.assertEqual(detect_system_language(), "ja")
        with mock.patch.dict(os.environ, {"LC_ALL": "", "LC_MESSAGES": "", "LANGUAGE": "zh_TW:en", "LANG": ""}, clear=False):
            self.assertEqual(detect_system_language(), "zh-TW")
        with mock.patch.dict(os.environ, {"LC_ALL": "C", "LC_MESSAGES": "", "LANGUAGE": "", "LANG": "C"}, clear=False):
            with mock.patch("goomini.i18n.locale.getlocale", return_value=(None, None)):
                self.assertEqual(detect_system_language(), "en")

        self.assertEqual(validate_language_setting("invalid"), "auto")
        self.assertEqual(validate_language_setting("zh-TW"), "zh-TW")
        self.assertEqual(validate_language_setting("auto"), "auto")

    def test_controller_live_language_switch_and_persistence(self) -> None:
        from PySide6.QtCore import QCoreApplication
        from goomini.config import Settings, load_settings
        from goomini.controller import GoominiController

        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False):
                ctrl = GoominiController(Settings())
                signals: list[str] = []
                ctrl.languageChanged.connect(lambda: signals.append(ctrl.effectiveLanguage))

                ctrl.setLanguage("ja")
                self.assertEqual(ctrl.language, "ja")
                self.assertEqual(ctrl.effectiveLanguage, "ja")
                self.assertEqual(ctrl.i18n["common.send"], "送信")

                ctrl.setLanguage("zh-TW")
                self.assertEqual(ctrl.effectiveLanguage, "zh-TW")
                self.assertEqual(ctrl.i18n["common.send"], "傳送")

                ctrl.setLanguage("de")
                self.assertEqual(ctrl.i18n["common.send"], "Senden")

                reloaded = load_settings()
                self.assertEqual(reloaded.language, "de")
                self.assertIn("ja", signals)
                self.assertIn("zh-TW", signals)
                self.assertIn("de", signals)

    def test_safe_placeholder_formatting_does_not_raise_on_missing_param(self) -> None:
        i18n = I18n("en")
        self.assertEqual(i18n.tr("question.title_multi", count=3), "Questions (3)")
        self.assertEqual(i18n.tr("question.title_multi"), "Questions ({count})")
        self.assertEqual(i18n.tr("nonexistent.key"), "nonexistent.key")


if __name__ == "__main__":
    unittest.main()
