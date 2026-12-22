"""D-Bus services for Goomini: single-instance app control (`org.goomini.App`) and KDE KRunner (`org.kde.krunner1`).

Uses `dbus-python` + GLib main loop on a dedicated daemon thread so complex
KRunner wire signatures (`a(sssida{sv})` and `a(sss)`) are marshalled with
100% fidelity, and marshals incoming commands back onto the Qt GUI thread via
queued signals.
"""

from __future__ import annotations

import os
import threading
from typing import Any, Callable

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage

from . import DBUS_APP_PATH, DBUS_RUNNER_PATH, DBUS_SERVICE, __version__

_URGENCY_BYTES = {"low": 0, "normal": 1, "critical": 2}
_MAX_PENDING_NOTIFICATIONS = 64


def notification_action_triggers_open(action_key: str) -> bool:
    """Return True if a Freedesktop notification action key should reopen Goomini."""
    return str(action_key) in ("default", "open")


def match_krunner_query(
    query: str,
    conversations: list[dict[str, Any]],
    prefix: str = "gem",
) -> list[tuple[str, str, str, int, float, dict[str, Any]]]:
    """Pure matching logic for KRunner (unit-testable without D-Bus).

    Returns list of tuples: (id, text, icon, category, relevance, properties).
    Category values follow Plasma 6 KRunner: 100=Exact, 70=Completion, 50=Recent, 30=Helper, 10=Possible.
    """
    raw = query.strip()
    if not raw:
        return []

    results: list[tuple[str, str, str, int, float, dict[str, Any]]] = []
    lower = raw.lower()
    pfx = prefix.strip().lower() or "gem"

    triggered = False
    prompt = ""
    for candidate in (f"{pfx} ", "ai ", "gemini ", "? "):
        if lower.startswith(candidate):
            triggered = True
            prompt = raw[len(candidate):].strip()
            break

    if lower in (pfx, "gemini", "goomini"):
        results.append(("action:show", "Ouvrir Goomini", "org.goomini", 100, 1.0, {"subtext": "Fenêtre principale Gemini"}))
        results.append(("action:hud", "Barre rapide Goomini", "org.goomini", 70, 0.9, {"subtext": "Reprendre la discussion en mode flottant"}))
        results.append(("action:hud-new", "Nouvelle discussion rapide (HUD)", "list-add", 70, 0.88, {"subtext": "Ouvrir le HUD sur une nouvelle conversation"}))
        results.append(("action:shot", "Capture d'écran → Goomini", "spectacle", 50, 0.75, {"subtext": "Analyser une région de l'écran"}))
        results.append(("action:clip", "Presse-papiers → Goomini", "edit-paste", 50, 0.7, {"subtext": "Envoyer le presse-papiers Wayland"}))
        return results

    if triggered and prompt:
        results.append(
            (
                f"ask:{prompt}",
                f"Demander à Gemini : {prompt}",
                "org.goomini",
                100,
                1.0,
                {"subtext": "Ouvrir la réponse dans Goomini"},
            )
        )
        results.append(
            (
                f"hud:{prompt}",
                f"Réponse rapide (HUD) : {prompt}",
                "org.goomini",
                70,
                0.92,
                {"subtext": "Afficher dans le HUD flottant"},
            )
        )
        return results

    if len(raw) >= 3:
        for conv in conversations:
            title = str(conv.get("title") or "")
            sid = str(conv.get("id") or "")
            if sid and title and lower in title.lower():
                rel = 0.85 if title.lower().startswith(lower) else 0.65
                results.append(
                    (
                        f"conv:{sid}",
                        title,
                        "org.goomini",
                        50,
                        rel,
                        {"subtext": f"Conversation Goomini · {conv.get('cwd', '')}"},
                    )
                )
                if len(results) >= 5:
                    break
    return results


class GoominiDBusHost(QObject):
    """Owns `org.goomini.App` on the session bus and exposes `/org/goomini/App` and `/runner`."""

    _dispatchSignal = Signal(str, object)

    def __init__(
        self,
        handlers: dict[str, Callable[..., Any]],
        get_conversations: Callable[[], list[dict[str, Any]]],
        get_prefix: Callable[[], str],
        on_runner_run: Callable[[str, str], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._handlers = handlers
        self._get_conversations = get_conversations
        self._get_prefix = get_prefix
        self._on_runner_run = on_runner_run
        self._dispatchSignal.connect(self._on_dispatch)

        self._loop: Any = None
        self._thread: threading.Thread | None = None
        self._bus: Any = None
        self._bus_name: Any = None
        self._objects: list[Any] = []
        self._registered = False
        self._notif_callbacks: dict[int, Callable[[], None]] = {}
        self._notif_tokens: dict[int, str] = {}
        self._notif_lock = threading.Lock()
        self._glib_idle_add: Any = None
        self._dbus_mod: Any = None

    @Slot(str, object)
    def _on_dispatch(self, name: str, args: tuple[Any, ...]) -> None:
        if name == "__krunner_run__":
            self._on_runner_run(str(args[0]), str(args[1]))
            return
        if name == "__notif_click__":
            cb = args[0] if args else None
            token = str(args[1]) if len(args) > 1 and args[1] else ""
            if token:
                # Wayland XDG activation token lets KWin 6 and GNOME Mutter raise/focus Goomini.
                os.environ["XDG_ACTIVATION_TOKEN"] = token
            if callable(cb):
                cb()
            return
        handler = self._handlers.get(name)
        if handler:
            handler(*args)

    def send_notification(
        self,
        title: str,
        body: str,
        *,
        icon: str = "org.goomini",
        urgency: str = "normal",
        timeout_ms: int = 5000,
        on_click: Callable[[], None] | None = None,
    ) -> bool:
        """Send a clickable Freedesktop D-Bus notification on the host's GLib loop.

        Returns True if scheduled over D-Bus, False if caller should fall back to notify-send.
        """
        if not self._registered or self._bus is None or self._glib_idle_add is None or self._dbus_mod is None:
            return False

        dbus = self._dbus_mod
        bus = self._bus
        urg_byte = _URGENCY_BYTES.get(str(urgency).lower(), 1)
        actions = ["default", "Ouvrir"] if on_click is not None else []
        expire = int(timeout_ms)

        def _do_notify() -> bool:
            try:
                if not bus.name_has_owner("org.freedesktop.Notifications"):
                    return False
                obj = bus.get_object("org.freedesktop.Notifications", "/org/freedesktop/Notifications")
                iface = dbus.Interface(obj, "org.freedesktop.Notifications")
                hints = dbus.Dictionary(
                    {
                        "urgency": dbus.Byte(urg_byte),
                        "desktop-entry": dbus.String("org.goomini"),
                    },
                    signature="sv",
                )
                nid = int(
                    iface.Notify(
                        dbus.String("Goomini"),
                        dbus.UInt32(0),
                        dbus.String(icon),
                        dbus.String(title),
                        dbus.String(body),
                        dbus.Array(actions, signature="s"),
                        hints,
                        dbus.Int32(expire),
                    )
                )
                if on_click is not None and nid > 0:
                    with self._notif_lock:
                        if len(self._notif_callbacks) >= _MAX_PENDING_NOTIFICATIONS:
                            oldest = next(iter(self._notif_callbacks))
                            self._notif_callbacks.pop(oldest, None)
                        self._notif_callbacks[nid] = on_click
            except Exception:
                pass
            return False

        try:
            self._glib_idle_add(_do_notify)
            return True
        except Exception:
            return False

    def register(self) -> bool:
        try:
            import dbus
            import dbus.mainloop.glib
            import dbus.service
            from gi.repository import GLib
        except ImportError:
            return False

        ready = threading.Event()
        ok_box = [False]
        host = self

        def run_loop() -> None:
            try:
                ml = dbus.mainloop.glib.DBusGMainLoop()
                bus = dbus.SessionBus(mainloop=ml, private=True)
                bus_name = dbus.service.BusName(DBUS_SERVICE, bus, do_not_queue=True)
            except Exception:
                ready.set()
                return

            class _AppObj(dbus.service.Object):
                @dbus.service.method(DBUS_SERVICE, in_signature="", out_signature="")
                def Show(self) -> None:
                    host._dispatchSignal.emit("show", ())

                @dbus.service.method(DBUS_SERVICE, in_signature="", out_signature="")
                def ToggleHud(self) -> None:
                    host._dispatchSignal.emit("toggle_hud", ())

                @dbus.service.method(DBUS_SERVICE, in_signature="", out_signature="")
                def ShowHud(self) -> None:
                    host._dispatchSignal.emit("show_hud", ())

                @dbus.service.method(DBUS_SERVICE, in_signature="", out_signature="")
                def ShowHudNew(self) -> None:
                    host._dispatchSignal.emit("show_hud_new", ())

                @dbus.service.method(DBUS_SERVICE, in_signature="", out_signature="")
                def ToggleHudNew(self) -> None:
                    host._dispatchSignal.emit("toggle_hud_new", ())

                @dbus.service.method(DBUS_SERVICE, in_signature="s", out_signature="")
                def Ask(self, prompt: str) -> None:
                    host._dispatchSignal.emit("ask", (str(prompt),))

                @dbus.service.method(DBUS_SERVICE, in_signature="s", out_signature="")
                def AskHud(self, prompt: str) -> None:
                    host._dispatchSignal.emit("ask_hud", (str(prompt),))

                @dbus.service.method(DBUS_SERVICE, in_signature="s", out_signature="")
                def OpenProject(self, path: str) -> None:
                    host._dispatchSignal.emit("open_project", (str(path),))

                @dbus.service.method(DBUS_SERVICE, in_signature="as", out_signature="")
                def AttachFiles(self, paths: list[str]) -> None:
                    host._dispatchSignal.emit("attach_files", ([str(p) for p in paths],))

                @dbus.service.method(DBUS_SERVICE, in_signature="as", out_signature="")
                def AskAboutFiles(self, paths: list[str]) -> None:
                    host._dispatchSignal.emit("ask_about_files", ([str(p) for p in paths],))

                @dbus.service.method(DBUS_SERVICE, in_signature="s", out_signature="")
                def OpenConversation(self, session_id: str) -> None:
                    host._dispatchSignal.emit("open_conversation", (str(session_id),))

                @dbus.service.method(DBUS_SERVICE, in_signature="", out_signature="")
                def CaptureAndAsk(self) -> None:
                    host._dispatchSignal.emit("capture_and_ask", ())

                @dbus.service.method(DBUS_SERVICE, in_signature="", out_signature="")
                def ToggleDictation(self) -> None:
                    host._dispatchSignal.emit("toggle_dictation", ())

                @dbus.service.method(DBUS_SERVICE, in_signature="", out_signature="")
                def ToggleDictationEdit(self) -> None:
                    host._dispatchSignal.emit("toggle_dictation_edit", ())

                @dbus.service.method(DBUS_SERVICE, in_signature="", out_signature="")
                def Quit(self) -> None:
                    host._dispatchSignal.emit("quit", ())

                @dbus.service.method(DBUS_SERVICE, in_signature="", out_signature="s")
                def GetVersion(self) -> str:
                    return str(__version__)

            class _RunnerObj(dbus.service.Object):
                @dbus.service.method("org.kde.krunner1", in_signature="", out_signature="a(sss)")
                def Actions(self):
                    return dbus.Array([], signature="(sss)")

                @dbus.service.method("org.kde.krunner1", in_signature="s", out_signature="a(sssida{sv})")
                def Match(self, query: str):
                    matches = match_krunner_query(str(query), host._get_conversations(), host._get_prefix())
                    out = []
                    for mid, text, icon, category, relevance, props in matches:
                        dprops = dbus.Dictionary(
                            {str(k): dbus.String(str(v)) for k, v in props.items()},
                            signature="sv",
                        )
                        out.append((str(mid), str(text), str(icon), dbus.Int32(category), dbus.Double(relevance), dprops))
                    return dbus.Array(out, signature="(sssida{sv})")

                @dbus.service.method("org.kde.krunner1", in_signature="ss", out_signature="")
                def Run(self, match_id: str, action_id: str) -> None:
                    host._dispatchSignal.emit("__krunner_run__", (str(match_id), str(action_id)))

            def _on_activation_token(nid: int, token: str) -> None:
                with host._notif_lock:
                    if int(nid) in host._notif_callbacks:
                        host._notif_tokens[int(nid)] = str(token)

            def _on_action_invoked(nid: int, action_key: str) -> None:
                if not notification_action_triggers_open(str(action_key)):
                    return
                with host._notif_lock:
                    cb = host._notif_callbacks.get(int(nid))
                    token = host._notif_tokens.pop(int(nid), "")
                if cb is not None:
                    host._dispatchSignal.emit("__notif_click__", (cb, token))

            def _on_notification_closed(nid: int, _reason: int) -> None:
                with host._notif_lock:
                    host._notif_callbacks.pop(int(nid), None)
                    host._notif_tokens.pop(int(nid), None)

            bus.add_signal_receiver(
                _on_activation_token,
                signal_name="ActivationToken",
                dbus_interface="org.freedesktop.Notifications",
                path="/org/freedesktop/Notifications",
            )
            bus.add_signal_receiver(
                _on_action_invoked,
                signal_name="ActionInvoked",
                dbus_interface="org.freedesktop.Notifications",
                path="/org/freedesktop/Notifications",
            )
            bus.add_signal_receiver(
                _on_notification_closed,
                signal_name="NotificationClosed",
                dbus_interface="org.freedesktop.Notifications",
                path="/org/freedesktop/Notifications",
            )

            self._bus = bus
            self._bus_name = bus_name
            self._dbus_mod = dbus
            self._glib_idle_add = GLib.idle_add
            self._objects = [_AppObj(bus, DBUS_APP_PATH), _RunnerObj(bus, DBUS_RUNNER_PATH)]
            self._loop = GLib.MainLoop()
            ok_box[0] = True
            ready.set()
            self._loop.run()

        self._thread = threading.Thread(target=run_loop, name="goomini-dbus", daemon=True)
        self._thread.start()
        ready.wait(timeout=3.0)
        self._registered = ok_box[0]
        return self._registered

    def unregister(self) -> None:
        if not self._registered:
            return
        self._registered = False
        if self._loop is not None:
            try:
                self._loop.quit()
            except Exception:
                pass
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        for obj in self._objects:
            try:
                obj.remove_from_connection()
            except Exception:
                pass
        self._objects.clear()
        self._bus_name = None
        self._glib_idle_add = None
        self._dbus_mod = None
        with self._notif_lock:
            self._notif_callbacks.clear()
            self._notif_tokens.clear()
        if self._bus is not None:
            try:
                self._bus.close()
            except Exception:
                pass
            self._bus = None


def send_dbus_command(method: str, *args: Any) -> bool:
    """Forward a command to an already-running Goomini instance over D-Bus."""
    bus = QDBusConnection.sessionBus()
    if not bus.isConnected():
        return False
    iface = QDBusInterface(DBUS_SERVICE, DBUS_APP_PATH, DBUS_SERVICE, bus)
    if not iface.isValid():
        return False
    reply = iface.call(method, *args)
    return reply.type() != QDBusMessage.MessageType.ErrorMessage


def get_running_version() -> str:
    """Return the version string of the running Goomini instance, or '' if unreachable."""
    bus = QDBusConnection.sessionBus()
    if not bus.isConnected():
        return ""
    iface = QDBusInterface(DBUS_SERVICE, DBUS_APP_PATH, DBUS_SERVICE, bus)
    if not iface.isValid():
        return ""
    reply = iface.call("GetVersion")
    if reply.type() == QDBusMessage.MessageType.ErrorMessage:
        return ""
    args = reply.arguments()
    return str(args[0]) if args else ""


def is_instance_running() -> bool:
    bus = QDBusConnection.sessionBus()
    if not bus.isConnected():
        return False
    iface = QDBusInterface(DBUS_SERVICE, DBUS_APP_PATH, DBUS_SERVICE, bus)
    return bool(iface.isValid())
