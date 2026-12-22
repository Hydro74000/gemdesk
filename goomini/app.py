"""Qt Application orchestrator for Goomini (MainWindow, HUD, Tray, D-Bus)."""

from __future__ import annotations

import signal
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication

from . import APP_ID
from .config import load_settings, project_root
from .controller import GoominiController
from .dbus_service import GoominiDBusHost
from .desktop_helpers import set_notification_dispatcher
from .tray import GoominiTray


class GoominiApp:
    def __init__(
        self,
        *,
        start_minimized: bool = False,
        initial_hud: bool = False,
        initial_ask: str = "",
        initial_project: str = "",
        initial_attach: list[str] | None = None,
        initial_ask_files: list[str] | None = None,
        initial_dictate: str = "",
    ) -> None:
        self._settings = load_settings()
        self._app = QApplication(sys.argv)
        self._app.setApplicationName("Goomini")
        self._app.setApplicationDisplayName("Goomini")
        self._app.setDesktopFileName(APP_ID)
        self._app.setQuitOnLastWindowClosed(False)

        icon_path = project_root() / "integrations" / "icons" / "org.goomini.svg"
        if icon_path.exists():
            self._app.setWindowIcon(QIcon(str(icon_path)))

        self._controller = GoominiController(self._settings)
        self._engine = QQmlApplicationEngine()
        self._engine.rootContext().setContextProperty("backend", self._controller)
        self._quitting = False

        qml_dir = Path(__file__).resolve().parent / "qml"
        self._engine.load(QUrl.fromLocalFile(str(qml_dir / "MainWindow.qml")))
        self._engine.load(QUrl.fromLocalFile(str(qml_dir / "HudWindow.qml")))
        self._engine.load(QUrl.fromLocalFile(str(qml_dir / "DictationPill.qml")))

        self._main_window = None
        self._hud_window = None
        self._dictation_pill = None
        for obj in self._engine.rootObjects():
            if obj.objectName() == "mainWindow":
                self._main_window = obj
            elif obj.objectName() == "hudWindow":
                self._hud_window = obj
            elif obj.objectName() == "dictationPill":
                self._dictation_pill = obj
        if self._main_window is None or self._hud_window is None or self._dictation_pill is None:
            raise RuntimeError("Impossible de charger MainWindow.qml, HudWindow.qml ou DictationPill.qml")

        self._main_window.activeChanged.connect(self._on_main_active_changed)
        self._main_window.closing.connect(self._on_main_closing)
        self._restore_window_geometry()

        # Controller window requests
        self._controller.requestShowMain.connect(self.show_main)
        self._controller.requestHideMain.connect(self.hide_main)
        self._controller.requestShowHud.connect(self.show_hud)
        self._controller.requestHideHud.connect(self.hide_hud)
        self._controller.requestToggleHud.connect(self.toggle_hud)
        self._controller.requestShowHudNew.connect(self._controller.openHudNewConversation)
        self._controller.requestToggleHudNew.connect(self.toggle_hud_new)
        self._controller.requestShowDictationPill.connect(self.show_dictation_pill)
        self._controller.requestHideDictationPill.connect(self.hide_dictation_pill)
        self._controller.requestRestart.connect(self.quit)

        # Tray
        self._tray = GoominiTray(self._controller, self.show_main, self.toggle_hud, self.quit)
        self._tray.show()

        # D-Bus single-instance + KRunner
        self._dbus = GoominiDBusHost(
            handlers={
                "show": self.show_main,
                "toggle_hud": self.toggle_hud,
                "show_hud": self.show_hud,
                "show_hud_new": self._controller.openHudNewConversation,
                "toggle_hud_new": self.toggle_hud_new,
                "ask": lambda p: self._controller.handle_external_ask(p, hud=False),
                "ask_hud": lambda p: self._controller.handle_external_ask(p, hud=True),
                "open_project": self._open_project,
                "attach_files": lambda paths: self._controller.handle_external_attach(paths, auto_ask=False),
                "ask_about_files": lambda paths: self._controller.handle_external_attach(paths, auto_ask=True),
                "open_conversation": lambda sid: (self.show_main(), self._controller.openConversation(sid)),
                "capture_and_ask": lambda: self._controller.captureScreenshot("region", "hud"),
                "toggle_dictation": lambda: self._controller.toggleDictation("dictate"),
                "toggle_dictation_edit": lambda: self._controller.toggleDictation("edit"),
                "quit": lambda: QTimer.singleShot(50, self.quit),
            },
            get_conversations=lambda: self._controller.conversationsModel.raw_items(),
            get_prefix=lambda: self._settings.krunner_prefix,
            on_runner_run=self._controller.handle_krunner_run,
        )
        if self._dbus.register():
            set_notification_dispatcher(self._dbus.send_notification)

        # Initial window visibility (never start hidden on GNOME when no system tray exists,
        # unless --minimized was passed explicitly e.g. by systemd --user).
        if initial_hud:
            self.show_hud()
        elif not (start_minimized or initial_dictate or (self._settings.start_minimized and self._tray.is_available())):
            self.show_main()

        # Start ACP backend
        self._controller.start()

        # Deferred startup actions (after ACP starts initializing)
        if initial_project:
            QTimer.singleShot(800, lambda: self._open_project(initial_project))
        if initial_attach:
            QTimer.singleShot(400, lambda: self._controller.handle_external_attach(initial_attach, auto_ask=False))
        if initial_ask_files:
            QTimer.singleShot(1200, lambda: self._controller.handle_external_attach(initial_ask_files, auto_ask=True))
        if initial_ask:
            QTimer.singleShot(1200, lambda: self._controller.handle_external_ask(initial_ask, hud=initial_hud))
        if initial_dictate:
            QTimer.singleShot(600, lambda: self._controller.toggleDictation(initial_dictate))

        # Allow Ctrl+C in terminal
        signal.signal(signal.SIGINT, lambda *_: self.quit())
        self._sig_timer = QTimer()
        self._sig_timer.start(250)
        self._sig_timer.timeout.connect(lambda: None)

    def _on_main_active_changed(self) -> None:
        if self._quitting or self._main_window is None:
            return
        try:
            self._controller.set_main_window_active(bool(self._main_window.isActive()))
        except RuntimeError:
            pass

    def _restore_window_geometry(self) -> None:
        if self._main_window is not None:
            w = max(820, int(self._settings.window_width))
            h = max(540, int(self._settings.window_height))
            self._main_window.setWidth(w)
            self._main_window.setHeight(h)
            if self._settings.window_x is not None and self._settings.window_y is not None:
                px, py = int(self._settings.window_x), int(self._settings.window_y)
                for screen in QGuiApplication.screens():
                    if screen.availableGeometry().contains(px + 40, py + 40):
                        self._main_window.setX(px)
                        self._main_window.setY(py)
                        break
            self._main_window.setProperty("_stateReady", True)
        if self._hud_window is not None:
            self._hud_window.setProperty("expandedWidth", max(520, int(self._settings.hud_expanded_width)))
            self._hud_window.setProperty("expandedHeight", max(320, int(self._settings.hud_expanded_height)))

    def _persist_window_geometry(self) -> None:
        if self._main_window is not None:
            try:
                is_max = bool(self._main_window.visibility() == self._main_window.Visibility.Maximized)
                self._controller.saveWindowState(
                    int(self._main_window.x()),
                    int(self._main_window.y()),
                    int(self._main_window.width()),
                    int(self._main_window.height()),
                    is_max,
                )
            except Exception:
                pass
        if self._hud_window is not None:
            try:
                self._controller.saveHudState(
                    int(self._hud_window.property("expandedWidth") or 780),
                    int(self._hud_window.property("expandedHeight") or 620),
                )
            except Exception:
                pass

    def _on_main_closing(self, close_event: QEvent) -> None:
        if self._quitting:
            return
        self._persist_window_geometry()
        if self._settings.close_to_tray and self._tray.is_available():
            close_event.ignore()
            if self._main_window is not None:
                self._main_window.hide()
        else:
            close_event.accept()
            self.quit()

    def _open_project(self, path: str) -> None:
        self.show_main()
        self._controller.setProjectDirectory(path)

    def show_main(self) -> None:
        if self._main_window is None:
            return
        try:
            if self._main_window.windowState() & Qt.WindowState.WindowMinimized:
                self._main_window.showNormal()
        except Exception:
            pass
        if not self._main_window.isVisible() and self._settings.window_maximized:
            self._main_window.showMaximized()
        else:
            self._main_window.show()
        self._main_window.raise_()
        self._main_window.requestActivate()

    def hide_main(self) -> None:
        if self._main_window is not None:
            self._main_window.hide()

    def show_hud(self) -> None:
        if self._hud_window is None:
            return
        screen = QGuiApplication.screenAt(QGuiApplication.primaryScreen().geometry().center()) or QGuiApplication.primaryScreen()
        if screen is not None:
            geom = screen.availableGeometry()
            w = self._hud_window.width() or 760
            x = geom.x() + (geom.width() - w) // 2
            y = geom.y() + int(geom.height() * 0.14)
            self._hud_window.setX(x)
            self._hud_window.setY(y)
        self._hud_window.show()
        self._hud_window.raise_()
        self._hud_window.requestActivate()

    def hide_hud(self) -> None:
        if self._hud_window is not None:
            self._hud_window.hide()

    def toggle_hud(self) -> None:
        if self._hud_window is None:
            return
        if self._hud_window.isVisible():
            self.hide_hud()
        else:
            self.show_hud()

    def toggle_hud_new(self) -> None:
        if self._hud_window is None:
            return
        if self._hud_window.isVisible():
            self.hide_hud()
        else:
            self._controller.openHudNewConversation()

    def show_dictation_pill(self) -> None:
        if self._dictation_pill is None:
            return
        screen = QGuiApplication.screenAt(QGuiApplication.primaryScreen().geometry().center()) or QGuiApplication.primaryScreen()
        if screen is not None:
            geom = screen.availableGeometry()
            w = self._dictation_pill.width() or 260
            h = self._dictation_pill.height() or 46
            self._dictation_pill.setX(geom.x() + (geom.width() - w) // 2)
            self._dictation_pill.setY(geom.y() + geom.height() - h - 56)
        self._dictation_pill.show()
        self._dictation_pill.raise_()

    def hide_dictation_pill(self) -> None:
        if self._dictation_pill is not None:
            self._dictation_pill.hide()

    def quit(self) -> None:
        if self._quitting:
            return
        self._persist_window_geometry()
        self._quitting = True
        self._tray.hide()
        set_notification_dispatcher(None)
        self._dbus.unregister()
        self._controller.shutdown()
        if self._hud_window is not None:
            try:
                self._hud_window.hide()
            except RuntimeError:
                pass
        if self._main_window is not None:
            try:
                self._main_window.activeChanged.disconnect(self._on_main_active_changed)
            except (RuntimeError, TypeError):
                pass
            try:
                self._main_window.hide()
            except RuntimeError:
                pass
        if self._dictation_pill is not None:
            try:
                self._dictation_pill.hide()
            except RuntimeError:
                pass
        self._dictation_pill = None
        self._hud_window = None
        self._main_window = None
        self._app.quit()

    def run(self) -> int:
        return self._app.exec()
