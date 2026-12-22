# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Goomini (onedir bundle used inside the AppImage)."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent

datas = [
    (str(ROOT / "goomini" / "qml"), "goomini/qml"),
    (str(ROOT / "goomini" / "i18n"), "goomini/i18n"),
    (str(ROOT / "integrations"), "integrations"),
    (str(ROOT / "scripts"), "scripts"),
]

# Include PySide6 QML plugins needed for QtQuick / QtQuick.Controls / Dialogs
datas += collect_data_files("PySide6", includes=["Qt/qml/QtQuick/**", "Qt/qml/QtQml/**"])

hiddenimports = [
    "PySide6.QtDBus",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuickControls2",
    "PySide6.QtWidgets",
    "PySide6.QtGui",
    "PySide6.QtSvg",
    "PySide6.QtNetwork",
    "dbus",
    "dbus.mainloop.glib",
    "dbus.service",
    "gi",
    "gi.repository.GLib",
]

excludes = [
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtDesigner",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "tkinter",
    "unittest",
    "pytest",
]

a = Analysis(
    [str(ROOT / "packaging" / "entry.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="goomini",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="goomini",
)
