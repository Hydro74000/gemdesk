"""KDE System Tray icon (`QSystemTrayIcon`) with live status and quick actions."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .config import project_root
from .controller import GoominiController


def _make_tray_icon(base_icon_path: Path, dot_color: str | None = None) -> QIcon:
    base = QIcon(str(base_icon_path)) if base_icon_path.exists() else QIcon.fromTheme("sparkles")
    if not dot_color:
        return base
    pm = base.pixmap(64, 64)
    if pm.isNull():
        pm = QPixmap(64, 64)
        pm.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(dot_color))
    painter.setPen(QColor("#1b1e24"))
    painter.drawEllipse(42, 42, 20, 20)
    painter.end()
    return QIcon(pm)


class GoominiTray:
    def __init__(
        self,
        controller: GoominiController,
        on_show: Callable[[], None],
        on_toggle_hud: Callable[[], None],
        on_quit: Callable[[], None],
    ) -> None:
        self._controller = controller
        self._on_show = on_show
        self._on_toggle_hud = on_toggle_hud
        self._on_quit = on_quit
        self._icon_path = project_root() / "integrations" / "icons" / "org.goomini.svg"

        self._tray = QSystemTrayIcon()
        self._tray.setIcon(_make_tray_icon(self._icon_path))
        self._tray.setToolTip("Goomini — Gemini")

        menu = QMenu()
        self._status_action = QAction("Initialisation…", menu)
        self._status_action.setEnabled(False)
        menu.addAction(self._status_action)

        self._quota_action = QAction("Quota : —", menu)
        self._quota_action.setEnabled(False)
        menu.addAction(self._quota_action)

        self._account_action = QAction("Compte : —", menu)
        self._account_action.setEnabled(False)
        menu.addAction(self._account_action)
        menu.addSeparator()

        act_show = QAction("", menu)
        act_show.triggered.connect(self._on_show)
        menu.addAction(act_show)
        self._act_show = act_show

        act_hud = QAction("", menu)
        act_hud.triggered.connect(self._on_toggle_hud)
        menu.addAction(act_hud)
        self._act_hud = act_hud

        act_hud_new = QAction("", menu)
        act_hud_new.triggered.connect(self._controller.openHudNewConversation)
        menu.addAction(act_hud_new)
        self._act_hud_new = act_hud_new

        act_new = QAction("", menu)
        act_new.triggered.connect(lambda: (self._on_show(), self._controller.newConversation()))
        menu.addAction(act_new)
        self._act_new = act_new

        menu.addSeparator()

        act_shot = QAction("", menu)
        act_shot.triggered.connect(lambda: self._controller.captureScreenshot("region", "main"))
        menu.addAction(act_shot)
        self._act_shot = act_shot

        act_clip = QAction("", menu)
        act_clip.triggered.connect(lambda: (self._on_show(), self._controller.attachClipboard("main")))
        menu.addAction(act_clip)
        self._act_clip = act_clip

        act_dictate = QAction("", menu)
        act_dictate.triggered.connect(lambda: self._controller.toggleDictation("dictate"))
        menu.addAction(act_dictate)
        self._act_dictate = act_dictate

        act_dictate_edit = QAction("", menu)
        act_dictate_edit.triggered.connect(lambda: self._controller.toggleDictation("edit"))
        menu.addAction(act_dictate_edit)
        self._act_dictate_edit = act_dictate_edit

        act_usage = QAction("", menu)
        act_usage.triggered.connect(self._controller.refreshUsage)
        menu.addAction(act_usage)
        self._act_usage = act_usage

        act_update = QAction("", menu)
        act_update.triggered.connect(self._controller.updateAgy)
        menu.addAction(act_update)
        self._act_update = act_update

        act_check_app = QAction("", menu)
        act_check_app.triggered.connect(lambda: self._controller.checkForUpdates(True))
        menu.addAction(act_check_app)
        self._act_check_app = act_check_app

        self._dl_update_action = QAction("", menu)
        self._dl_update_action.setVisible(False)
        self._dl_update_action.triggered.connect(self._controller.downloadAndInstallUpdate)
        menu.addAction(self._dl_update_action)

        account_menu = menu.addMenu("")
        self._account_menu = account_menu
        act_switch = QAction("", account_menu)
        act_switch.triggered.connect(self._controller.switchAccount)
        account_menu.addAction(act_switch)
        self._act_switch = act_switch

        act_logout = QAction("", account_menu)
        act_logout.triggered.connect(self._controller.logoutAccount)
        account_menu.addAction(act_logout)
        self._act_logout = act_logout

        menu.addSeparator()

        self._restart_action = QAction("", menu)
        self._restart_action.setVisible(False)
        self._restart_action.triggered.connect(self._controller.restartForUpdate)
        menu.addAction(self._restart_action)

        act_quit = QAction("", menu)
        act_quit.triggered.connect(self._on_quit)
        menu.addAction(act_quit)
        self._act_quit = act_quit

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_activated)

        controller.statusTextChanged.connect(self._sync_status)
        controller.busyChanged.connect(self._sync_status)
        controller.connectedChanged.connect(self._sync_status)
        controller.pendingPermissionChanged.connect(self._sync_status)
        controller.usageChanged.connect(self._sync_quota)
        controller.accountChanged.connect(self._sync_account)
        controller.appUpdateChanged.connect(self._sync_update)
        controller.languageChanged.connect(self._sync_language)
        self._sync_language()
        self._sync_status()
        self._sync_quota()
        self._sync_account()
        self._sync_update()

    def _sync_language(self) -> None:
        tr = self._controller._i18n.tr
        self._act_show.setText(tr("tray.open"))
        self._act_hud.setText(tr("tray.hud"))
        self._act_hud_new.setText(tr("tray.hud_new"))
        self._act_new.setText(tr("tray.new_conv"))
        self._act_shot.setText(tr("tray.shot"))
        self._act_clip.setText(tr("tray.clip"))
        self._act_dictate.setText(tr("tray.dictate"))
        self._act_dictate_edit.setText(tr("tray.dictate_edit"))
        self._act_usage.setText(tr("tray.refresh_usage"))
        self._act_update.setText(tr("tray.update_agy"))
        self._act_check_app.setText(tr("tray.check_updates"))
        self._account_menu.setTitle(tr("tray.account_menu"))
        self._act_switch.setText(tr("tray.switch_account"))
        self._act_logout.setText(tr("tray.logout"))
        self._restart_action.setText(tr("tray.restart_update"))
        self._act_quit.setText(tr("tray.quit"))
        self._sync_quota()
        self._sync_account()
        self._sync_update()

    def is_available(self) -> bool:
        return bool(QSystemTrayIcon.isSystemTrayAvailable())

    def show(self) -> None:
        if self.is_available():
            self._tray.show()

    def hide(self) -> None:
        self._tray.hide()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._on_toggle_hud()
        elif reason == QSystemTrayIcon.ActivationReason.MiddleClick:
            self._on_show()

    def _sync_status(self) -> None:
        c = self._controller
        self._status_action.setText(c.statusText)
        if c.pendingPermissionCount > 0:
            dot = "#f67400"
        elif not c.connected:
            dot = "#da4453"
        elif c.busy:
            dot = "#3daee9"
        else:
            dot = "#27ae60"
        self._tray.setIcon(_make_tray_icon(self._icon_path, dot))
        self._tray.setToolTip(f"Goomini — {c.statusText}")

    def _sync_quota(self) -> None:
        tr = self._controller._i18n.tr
        p5 = self._controller.quota5hPercent
        pw = self._controller.quotaWeeklyPercent
        if p5 >= 0:
            self._quota_action.setText(tr("tray.quota_label", p5=p5, pw=pw))
            self._tray.setToolTip(f"Goomini — {self._controller.statusText}\n{tr('tray.quota_label', p5=p5, pw=pw)}")
        else:
            self._quota_action.setText(tr("tray.quota_empty"))

    def _sync_account(self) -> None:
        c = self._controller
        tr = c._i18n.tr
        if c.accountSwitching:
            self._account_action.setText(tr("tray.account_switching"))
        elif c.accountEmail:
            self._account_action.setText(tr("settings.account_email", email=c.accountEmail))
        elif c.accountSignedIn:
            self._account_action.setText(tr("settings.account_connected"))
        else:
            self._account_action.setText(tr("settings.account_disconnected"))

    def _sync_update(self) -> None:
        c = self._controller
        tr = c._i18n.tr
        self._restart_action.setVisible(bool(c.appUpdateReady))
        self._dl_update_action.setVisible(bool(c.appUpdateAvailable and not c.appUpdateReady and not c.appUpdateDownloading and c.isRunningAppImage))
        if c.appUpdateVersion:
            self._dl_update_action.setText(tr("tray.download_update", version=c.appUpdateVersion))
