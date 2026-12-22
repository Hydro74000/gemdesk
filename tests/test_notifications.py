"""Unit tests for clickable Freedesktop desktop notifications."""

from __future__ import annotations

import sys
import unittest
from unittest.mock import MagicMock, patch

from PySide6.QtCore import QCoreApplication

from goomini import desktop_helpers
from goomini.controller import GoominiController
from goomini.dbus_service import GoominiDBusHost, notification_action_triggers_open


class TestNotifications(unittest.TestCase):
    def tearDown(self) -> None:
        desktop_helpers.set_notification_dispatcher(None)

    def test_action_key_matching(self) -> None:
        self.assertTrue(notification_action_triggers_open("default"))
        self.assertTrue(notification_action_triggers_open("open"))
        self.assertFalse(notification_action_triggers_open("dismiss"))
        self.assertFalse(notification_action_triggers_open(""))

    def test_dispatcher_used_before_notify_send_fallback(self) -> None:
        calls: list[tuple[str, str, str, int, object]] = []
        cb = lambda: None

        def fake_dispatch(title, body, *, icon, urgency, timeout_ms, on_click):
            calls.append((title, body, urgency, timeout_ms, on_click))
            return True

        desktop_helpers.set_notification_dispatcher(fake_dispatch)
        with patch("goomini.desktop_helpers.subprocess.Popen") as popen:
            desktop_helpers.notify("Titre", "Corps", urgency="critical", timeout_ms=8000, on_click=cb)
            popen.assert_not_called()
        self.assertEqual(calls, [("Titre", "Corps", "critical", 8000, cb)])

    def test_falls_back_to_notify_send_when_dispatcher_unavailable(self) -> None:
        desktop_helpers.set_notification_dispatcher(lambda *a, **kw: False)
        with (
            patch("goomini.desktop_helpers.command_exists", return_value=True),
            patch("goomini.desktop_helpers.subprocess.Popen") as popen,
        ):
            desktop_helpers.notify("Titre", "Corps")
            popen.assert_called_once()
            cmd = popen.call_args.args[0]
            self.assertEqual(cmd[0], "notify-send")
            self.assertIn("Titre", cmd)
            self.assertIn("Corps", cmd)

    def test_dbus_host_dispatches_notification_click_callback(self) -> None:
        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        host = GoominiDBusHost(
            handlers={},
            get_conversations=lambda: [],
            get_prefix=lambda: "gem",
            on_runner_run=lambda *_: None,
        )
        clicked = []
        host._on_dispatch("__notif_click__", (lambda: clicked.append(True), "wayland-tok-123"))
        self.assertEqual(clicked, [True])
        import os
        self.assertEqual(os.environ.get("XDG_ACTIVATION_TOKEN"), "wayland-tok-123")
        os.environ.pop("XDG_ACTIVATION_TOKEN", None)

    def test_controller_open_from_notification_shows_main_and_switches_session(self) -> None:
        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        ctrl = GoominiController()
        shown = []
        opened = []
        ctrl.requestShowMain.connect(lambda: shown.append(True))
        ctrl.openConversation = MagicMock(side_effect=lambda sid: opened.append(sid))  # type: ignore[method-assign]

        ctrl._current_session_id = "s-active"
        ctrl._open_from_notification("s-bg")
        self.assertEqual(shown, [True])
        self.assertEqual(opened, ["s-bg"])

        # Same active conversation or empty ID -> just show window
        ctrl._open_from_notification("s-active")
        ctrl._open_from_notification("")
        self.assertEqual(len(shown), 3)
        self.assertEqual(opened, ["s-bg"])

        # Deleted conversation -> just show window, don't try to reopen
        ctrl._deleted_session_ids.add("s-del")
        ctrl._open_from_notification("s-del")
        self.assertEqual(len(shown), 4)
        self.assertEqual(opened, ["s-bg"])


if __name__ == "__main__":
    unittest.main()
