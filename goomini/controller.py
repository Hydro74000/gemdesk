"""Central Qt controller bridging ACP client, agy CLI, KDE desktop helpers, and QML."""

from __future__ import annotations

import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot

from . import __version__
from .acp_client import AcpClient, AcpError
from .agy_cli import (
    UsageReport,
    delete_conversation,
    fetch_auth_status,
    fetch_models,
    fetch_usage,
    fetch_version,
    login_agy,
    logout_agy,
    rename_conversation,
    run_agy_update,
)
from .config import (
    Settings,
    add_recent_project,
    detect_desktop_environment,
    load_kde_palette,
    load_settings,
    save_settings,
)
from .desktop_helpers import (
    VoiceRecorder,
    capture_screenshot,
    copy_to_clipboard,
    encode_file_to_acp_block,
    notify,
    read_clipboard,
    read_clipboard_image,
)
from .dictation import (
    WHISPER_MODELS,
    WHISPER_MODEL_SIZES,
    build_cleanup_prompt,
    build_dictation_prompt,
    clean_transcript_output,
    copy_and_paste_text,
    detect_injection_backend,
    detect_whisper_backend,
    download_whisper_model,
    read_selected_text,
    transcribe_with_whisper,
)
from .installer import check_integrations_status, install_integrations
from .i18n import I18n
from .markdown_fmt import markdown_to_qt_html
from .memory import (
    allowed_memory_roots,
    create_memory_entry,
    delete_memory_entry,
    list_memory_entries,
    promote_to_memory,
    save_memory_entry,
)
from .web_chat import build_task_to_web_brief, open_gemini_web, wrap_web_to_task_context
from .self_update import (
    ReleaseInfo,
    appimage_fingerprint,
    current_appimage_path,
    detect_channel,
    download_and_replace_appimage,
    fetch_latest_release,
    file_sha256,
    is_release_update_available,
    spawn_replacement_process,
)
from .models import (
    ConversationsModel,
    MessagesModel,
    extract_plan_steps,
    extract_questions,
    format_question_answers,
    is_ask_question_call,
    is_update_steps_call,
    update_tool_call_entry,
)


class GoominiController(QObject):
    """Backend exposed to QML as `backend`."""

    # Internal thread-marshaling signals
    _acpUpdateReceived = Signal(str, object)
    _acpPermissionReceived = Signal(object, object)
    _acpExited = Signal(object)
    _acpErrorLog = Signal(str)
    _readySignal = Signal(bool, str)
    _sessionCreatedSignal = Signal(object, str)
    _sessionCreatedAndSendSignal = Signal(object, str, str, object, bool)
    _sessionForkedSignal = Signal(object, str, str)
    _sessionLoadedSignal = Signal(object, str)
    _sessionsListedSignal = Signal(object)
    _usageUpdatedSignal = Signal(object)
    _modelsUpdatedSignal = Signal(object)
    _versionUpdatedSignal = Signal(str)
    _promptDoneSignal = Signal(str, object, str)
    _screenshotDoneSignal = Signal(str, str, bool)
    _toastSignal = Signal(str, str)
    _agyUpdateLineSignal = Signal(str)
    _agyUpdateDoneSignal = Signal(bool, str)
    _integrationsDoneSignal = Signal(bool, str)
    _accountUpdatedSignal = Signal(bool, str, str)
    _accountLineSignal = Signal(str)
    _accountSwitchDoneSignal = Signal(bool, str, str)
    _updateCheckDoneSignal = Signal(object, bool, str)
    _updateProgressSignal = Signal(int)
    _updateInstallDoneSignal = Signal(bool, str)
    _dictationDoneSignal = Signal(bool, str, str, str)  # ok, text, mode, error
    _whisperDlProgressSignal = Signal(int, str)
    _whisperDlDoneSignal = Signal(bool, str)

    # Public QML property signals
    busyChanged = Signal()
    connectedChanged = Signal()
    statusTextChanged = Signal()
    currentSessionChanged = Signal()
    currentCwdChanged = Signal()
    configChanged = Signal()
    usageChanged = Signal()
    pendingPermissionChanged = Signal()
    attachmentsChanged = Signal()
    recordingChanged = Signal()
    hudStateChanged = Signal()
    settingsChanged = Signal()
    themeChanged = Signal()
    languageChanged = Signal()
    requestShowMain = Signal()
    requestHideMain = Signal()
    requestShowHud = Signal()
    requestHideHud = Signal()
    requestToggleHud = Signal()
    requestShowHudNew = Signal()
    requestToggleHudNew = Signal()
    scrollToBottom = Signal()
    agyVersionChanged = Signal()
    agyUpdateChanged = Signal()
    integrationsChanged = Signal()
    accountChanged = Signal()
    memoryChanged = Signal()
    requestPromoteMemory = Signal(str, str)
    requestWebTransferDialog = Signal(str)
    requestInsertDraft = Signal(str, bool)
    appUpdateChanged = Signal()
    requestRestart = Signal()
    tierNameChanged = Signal()
    queueChanged = Signal()
    dictationStateChanged = Signal()
    requestShowDictationPill = Signal()
    requestHideDictationPill = Signal()
    errorToast = Signal(str, str)

    def __init__(self, settings: Settings | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._settings = settings or load_settings()
        self._desktop_env = detect_desktop_environment()
        self._i18n = I18n(self._settings.language)
        self._palette = load_kde_palette(theme_mode=self._settings.theme_mode)
        self._agy_version = ""
        self._agy_updating = False
        self._agy_update_status = ""
        self._agy_update_log = ""
        self._integrations_status = check_integrations_status()
        self._integrations_installing = False
        self._account_signed_in = False
        self._account_email = ""
        self._account_switching = False
        self._account_status = ""
        self._memory_entries: list[dict[str, Any]] = []
        self._memory_token_total = 0
        self._memory_status = ""
        self._initial_appimage_fp = appimage_fingerprint()
        self._app_update_ready = False
        self._app_update_available = False
        self._app_update_dismissed = False
        self._app_update_checking = False
        self._app_update_downloading = False
        self._app_update_progress = 0
        self._app_update_version = ""
        self._app_update_status = ""
        self._app_update_html_url = ""
        self._pending_release: ReleaseInfo | None = None
        self._tier_name = ""

        self._connected = False
        self._connecting = False
        self._busy = False
        self._status_text = self._i18n.tr("common.in_progress")
        self._current_session_id = ""
        self._current_session_title = self._i18n.tr("common.new_conversation")
        self._current_cwd = self._settings.default_cwd
        self._active_assistant_row = -1
        self._active_plan: list[dict[str, Any]] = []
        self._loading_session = False
        self._session_gen = 0
        self._replay_events: list[dict[str, Any]] = []
        self._stream_dirty_row = -1
        self._stream_scroll_pending = False
        self._last_stream_kind = ""
        self._session_states: dict[str, dict[str, Any]] = {}
        self._deleted_session_ids: set[str] = set()
        self._queue_seq = 0

        self._model_options: list[dict[str, str]] = []
        self._effort_options: list[dict[str, str]] = [
            {"value": "low", "name": "Low"},
            {"value": "medium", "name": "Medium"},
            {"value": "high", "name": "High"},
            {"value": "xhigh", "name": "Extra"},
        ]
        self._mode_options: list[dict[str, str]] = [
            {"value": "default", "name": "Demander", "description": "Demande avant les éditions et commandes."},
            {"value": "accept-edits", "name": "Éditions auto", "description": "Approuve les éditions dans le projet."},
            {"value": "auto", "name": "Auto", "description": "Approuve les éditions et commandes sûres."},
            {"value": "plan", "name": "Plan", "description": "Planifie avant d'agir."},
        ]
        self._current_model = self._settings.default_model
        self._current_effort = self._settings.default_effort
        self._current_mode = self._settings.default_mode

        self._usage = UsageReport()
        self._usage_dict: dict[str, Any] = self._usage.to_dict()

        self._permission_queue: list[dict[str, Any]] = []
        self._attachments: list[dict[str, str]] = []

        self._recorder = VoiceRecorder(sample_rate=self._settings.audio_sample_rate)
        self._recording = False
        self._recording_seconds = 0
        self._recording_target = "main"  # "main" | "hud"
        self._rec_timer = QTimer(self)
        self._rec_timer.setInterval(1000)
        self._rec_timer.timeout.connect(self._on_rec_tick)

        # Quick Write / Voice dictation state
        self._dictation_recorder = VoiceRecorder(sample_rate=self._settings.audio_sample_rate)
        self._dictation_state = "idle"      # idle | recording | processing | done | error
        self._dictation_mode = "dictate"    # dictate | edit | in_app | in_app_hud
        self._dictation_seconds = 0
        self._dictation_message = ""
        self._dictation_selection = ""
        self._dictation_timer = QTimer(self)
        self._dictation_timer.setInterval(1000)
        self._dictation_timer.timeout.connect(self._on_dictation_tick)
        self._dictation_hide_timer = QTimer(self)
        self._dictation_hide_timer.setSingleShot(True)
        self._dictation_hide_timer.timeout.connect(self._hide_dictation_pill)
        self._dictation_lock = threading.Lock()
        self._dictation_buffers: dict[str, list[str]] = {}
        self._dictation_status_map: dict[str, Any] = {}
        self._whisper_downloading = False
        self._whisper_download_progress = 0
        self._whisper_download_status = ""
        self._refresh_dictation_status_cache()

        # HUD state
        self._hud_busy = False
        self._hud_expanded = False
        self._hud_response_raw = ""
        self._hud_response_html = ""
        self._hud_status = ""
        self._hud_attachments: list[dict[str, str]] = []
        self._hud_session_id = ""
        self._hud_turn_active = False

        # Qt models
        self._conversations_model = ConversationsModel(self)
        self._messages_model = MessagesModel(self._render_markdown, self)

        # ACP client
        self._acp = self._make_acp_client()

        # Connect internal signals
        self._acpUpdateReceived.connect(self._handle_acp_update)
        self._acpPermissionReceived.connect(self._handle_acp_permission)
        self._acpExited.connect(self._handle_acp_exit)
        self._acpErrorLog.connect(self._handle_acp_stderr)
        self._readySignal.connect(self._handle_ready)
        self._sessionCreatedSignal.connect(self._handle_session_created)
        self._sessionCreatedAndSendSignal.connect(self._handle_session_created_and_send)
        self._sessionForkedSignal.connect(self._handle_session_forked)
        self._sessionLoadedSignal.connect(self._handle_session_loaded)
        self._sessionsListedSignal.connect(self._handle_sessions_listed)
        self._usageUpdatedSignal.connect(self._handle_usage_updated)
        self._modelsUpdatedSignal.connect(self._handle_models_updated)
        self._versionUpdatedSignal.connect(self._handle_version_updated)
        self._promptDoneSignal.connect(self._handle_prompt_done)
        self._screenshotDoneSignal.connect(self._handle_screenshot_done)
        self._toastSignal.connect(self.errorToast)
        self._agyUpdateLineSignal.connect(self._handle_agy_update_line)
        self._agyUpdateDoneSignal.connect(self._handle_agy_update_done)
        self._integrationsDoneSignal.connect(self._handle_integrations_done)
        self._accountUpdatedSignal.connect(self._handle_account_updated)
        self._accountLineSignal.connect(self._handle_account_line)
        self._accountSwitchDoneSignal.connect(self._handle_account_switch_done)
        self._updateCheckDoneSignal.connect(self._handle_update_check_done)
        self._updateProgressSignal.connect(self._handle_update_progress)
        self._updateInstallDoneSignal.connect(self._handle_update_install_done)
        self._dictationDoneSignal.connect(self._handle_dictation_done)
        self._whisperDlProgressSignal.connect(self._handle_whisper_dl_progress)
        self._whisperDlDoneSignal.connect(self._handle_whisper_dl_done)

        # Periodic usage refresh timer
        self._usage_timer = QTimer(self)
        self._usage_timer.timeout.connect(self.refreshUsage)
        self._usage_timer.start(max(30, self._settings.usage_refresh_seconds) * 1000)

        # Watch AppImage file for replacement (e.g., Gear Lever / AppImageUpdate)
        self._appimage_timer = QTimer(self)
        self._appimage_timer.setInterval(30_000)
        self._appimage_timer.timeout.connect(self._check_appimage_update)
        if self._initial_appimage_fp is not None:
            self._appimage_timer.start()

        # Periodic remote GitHub Releases check (every 6h)
        self._remote_update_timer = QTimer(self)
        self._remote_update_timer.setInterval(6 * 3600 * 1000)
        self._remote_update_timer.timeout.connect(lambda: self.checkForUpdates(False))
        if self._settings.check_updates_enabled:
            self._remote_update_timer.start()

        # Coalesce live streaming Markdown renders & scrolls (~16 fps)
        self._stream_flush_timer = QTimer(self)
        self._stream_flush_timer.setSingleShot(True)
        self._stream_flush_timer.setInterval(60)
        self._stream_flush_timer.timeout.connect(self._flush_stream_updates)

        self._main_window_active = False

    def _on_acp_update_raw(self, sid: str, upd: dict[str, Any]) -> None:
        with self._dictation_lock:
            buf = self._dictation_buffers.get(sid)
        if buf is not None:
            if str(upd.get("sessionUpdate", "")) == "agent_message_chunk":
                content = upd.get("content") or {}
                text = str(content.get("text", "")) if isinstance(content, dict) else ""
                if text:
                    with self._dictation_lock:
                        buf.append(text)
            return
        self._acpUpdateReceived.emit(sid, upd)

    def _on_acp_permission_raw(self, rid: Any, params: dict[str, Any]) -> None:
        sid = str(params.get("sessionId", ""))
        with self._dictation_lock:
            is_dict = sid in self._dictation_buffers
        if is_dict:
            try:
                self._acp.reply_permission(rid, None)
            except AcpError:
                pass
            return
        self._acpPermissionReceived.emit(rid, params)

    def _make_acp_client(self) -> AcpClient:
        return AcpClient(
            agy_binary=self._settings.agy_binary,
            sandbox=self._settings.sandbox,
            on_update=self._on_acp_update_raw,
            on_permission=self._on_acp_permission_raw,
            on_stderr=lambda line: self._acpErrorLog.emit(line),
            on_exit=lambda code: self._acpExited.emit(code),
        )

    def _render_markdown(self, text: str) -> str:
        return markdown_to_qt_html(
            text,
            code_bg=self._palette["codeBg"],
            border_color=self._palette["border"],
            accent=self._palette["accent"],
            muted=self._palette["textMuted"],
        )

    def set_main_window_active(self, active: bool) -> None:
        self._main_window_active = active

    # ── Lifecycle ─────────────────────────────────────────────────────────

    def start(self) -> None:
        self._connect_acp_async()
        self.refreshUsage()
        self.refreshAccount()
        self._fetch_version_and_models_async()
        if self._settings.check_updates_enabled:
            QTimer.singleShot(5000, lambda: self.checkForUpdates(False))

    def shutdown(self) -> None:
        self._usage_timer.stop()
        self._appimage_timer.stop()
        self._remote_update_timer.stop()
        self._stream_flush_timer.stop()
        self._rec_timer.stop()
        if self._recorder.is_recording:
            self._recorder.cancel()
        self._acp.stop()

    def _connect_acp_async(self) -> None:
        if self._connecting:
            return
        self._connecting = True
        self._set_status("Connexion à agy acp…")

        def worker() -> None:
            try:
                self._acp.start(timeout=20.0)
                self._readySignal.emit(True, "")
            except Exception as exc:
                self._readySignal.emit(False, str(exc))

        threading.Thread(target=worker, daemon=True, name="goomini-init").start()

    def _fetch_version_and_models_async(self) -> None:
        agy_bin = self._settings.agy_binary

        def worker() -> None:
            ver = fetch_version(agy_bin)
            if ver:
                self._versionUpdatedSignal.emit(ver)
            models = fetch_models(agy_bin)
            if models:
                self._modelsUpdatedSignal.emit(models)

        threading.Thread(target=worker, daemon=True, name="goomini-meta").start()

    @Slot(str)
    def _handle_version_updated(self, ver: str) -> None:
        if ver and ver != self._agy_version:
            self._agy_version = ver
            self.agyVersionChanged.emit()

    @Slot(bool, str)
    def _handle_ready(self, ok: bool, error: str) -> None:
        self._connecting = False
        self._connected = ok
        self.connectedChanged.emit()
        if ok:
            self._set_status(self._i18n.tr("common.ready"))
            self.refreshConversations()
            if not self._current_session_id:
                self.newConversation()
        else:
            self._set_status(f"{self._i18n.tr('common.offline')} : {error}")
            self.errorToast.emit("Connexion agy acp échouée", error)

    @Slot(object)
    def _handle_acp_exit(self, code: object) -> None:
        self._connected = False
        self._busy = False
        self._hud_busy = False
        self._hud_turn_active = False
        for st in self._session_states.values():
            st["busy"] = False
            st["inflight"] = 0
        self._sync_conversation_badges()
        self.connectedChanged.emit()
        self.busyChanged.emit()
        self.hudStateChanged.emit()
        self._set_status(f"Serveur ACP arrêté (code {code})")

    @Slot(str)
    def _handle_acp_stderr(self, _line: str) -> None:
        # Kept quiet unless needed; could log to cache dir later.
        pass

    def _set_status(self, text: str) -> None:
        if self._status_text != text:
            self._status_text = text
            self.statusTextChanged.emit()

    # ── Qt Properties ─────────────────────────────────────────────────────

    @Property(QObject, constant=True)
    def conversationsModel(self) -> ConversationsModel:
        return self._conversations_model

    @Property(QObject, constant=True)
    def messagesModel(self) -> MessagesModel:
        return self._messages_model

    @Property("QVariantMap", notify=themeChanged)
    def theme(self) -> dict[str, Any]:
        return self._palette

    @Property(bool, notify=connectedChanged)
    def connected(self) -> bool:
        return self._connected

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._is_session_busy(self._current_session_id)

    @Property("QVariantList", notify=queueChanged)
    def queuedMessages(self) -> list[dict[str, Any]]:
        st = self._session_states.get(self._current_session_id)
        return list(st.get("queue") or []) if st else []

    @Property(int, notify=queueChanged)
    def queuedCount(self) -> int:
        return len(self.queuedMessages)

    def _get_session_state(self, sid: str) -> dict[str, Any]:
        st = self._session_states.get(sid)
        if st is None:
            st = {
                "busy": False,
                "inflight": 0,
                "cancelled": False,
                "status": "Prêt",
                "messages": [],
                "active_row": -1,
                "last_stream_kind": "",
                "queue": [],
            }
            self._session_states[sid] = st
        return st

    def _is_session_busy(self, sid: str) -> bool:
        if not sid:
            return False
        return bool(self._session_states.get(sid, {}).get("busy", False))

    def _sync_conversation_badges(self) -> None:
        busy_ids = {sid for sid, st in self._session_states.items() if st.get("busy")}
        queued_counts = {
            sid: len(st.get("queue") or [])
            for sid, st in self._session_states.items()
            if st.get("queue")
        }
        self._conversations_model.set_runtime_badges(busy_ids, queued_counts)

    def _snapshot_current_session(self) -> None:
        """Persist active session's live messages in memory before switching away (never cancels)."""
        self._stream_flush_timer.stop()
        self._flush_stream_updates()
        sid = self._current_session_id
        if not sid:
            return
        st = self._session_states.get(sid)
        if st and (st.get("busy") or st.get("queue")):
            st["messages"] = self._messages_model.snapshot()
            st["active_row"] = self._active_assistant_row
            st["last_stream_kind"] = self._last_stream_kind
            st["status"] = self._status_text

    @Property(str, notify=statusTextChanged)
    def statusText(self) -> str:
        return self._status_text

    @Property(str, notify=currentSessionChanged)
    def currentSessionId(self) -> str:
        return self._current_session_id

    @Property(str, notify=currentSessionChanged)
    def currentSessionTitle(self) -> str:
        return self._current_session_title

    @Property(str, notify=currentCwdChanged)
    def currentCwd(self) -> str:
        return self._current_cwd

    @Property(str, notify=currentCwdChanged)
    def currentCwdShort(self) -> str:
        return Path(self._current_cwd).name or self._current_cwd

    @Property("QVariantList", notify=configChanged)
    def modelOptions(self) -> list[dict[str, str]]:
        return self._model_options

    @Property("QVariantList", notify=configChanged)
    def effortOptions(self) -> list[dict[str, str]]:
        return self._effort_options

    @Property("QVariantList", notify=configChanged)
    def modeOptions(self) -> list[dict[str, str]]:
        return self._mode_options

    @Property(str, notify=configChanged)
    def currentModel(self) -> str:
        return self._current_model

    @Property(str, notify=configChanged)
    def currentEffort(self) -> str:
        return self._current_effort

    @Property(str, notify=configChanged)
    def currentMode(self) -> str:
        return self._current_mode

    @Property("QVariantMap", notify=usageChanged)
    def usageData(self) -> dict[str, Any]:
        return self._usage_dict

    @Property(int, notify=usageChanged)
    def quota5hPercent(self) -> int:
        return self._usage.primary_5h_percent()

    @Property(int, notify=usageChanged)
    def quotaWeeklyPercent(self) -> int:
        return self._usage.primary_weekly_percent()

    @Property("QVariantMap", notify=pendingPermissionChanged)
    def pendingPermission(self) -> dict[str, Any]:
        return self._permission_queue[0] if self._permission_queue else {}

    @Property(int, notify=pendingPermissionChanged)
    def pendingPermissionCount(self) -> int:
        return len(self._permission_queue)

    @Property("QVariantList", notify=attachmentsChanged)
    def attachments(self) -> list[dict[str, str]]:
        return self._attachments

    @Property(bool, notify=recordingChanged)
    def isRecording(self) -> bool:
        return self._recording

    @Property(int, notify=recordingChanged)
    def recordingSeconds(self) -> int:
        return self._recording_seconds

    @Property(str, notify=recordingChanged)
    def recordingTarget(self) -> str:
        return self._recording_target

    @Property(bool, notify=hudStateChanged)
    def hudBusy(self) -> bool:
        return self._hud_busy

    @Property(bool, notify=hudStateChanged)
    def hudExpanded(self) -> bool:
        return self._hud_expanded

    @Property(str, notify=hudStateChanged)
    def hudResponseHtml(self) -> str:
        return self._hud_response_html

    @Property(str, notify=hudStateChanged)
    def hudStatus(self) -> str:
        return self._hud_status

    @Property("QVariantList", notify=hudStateChanged)
    def hudAttachments(self) -> list[dict[str, str]]:
        return self._hud_attachments

    @Property("QVariantMap", notify=settingsChanged)
    def settingsMap(self) -> dict[str, Any]:
        return self._settings.to_dict()

    @Property(str, notify=languageChanged)
    def language(self) -> str:
        return self._i18n.configured_language

    @Property(str, notify=languageChanged)
    def effectiveLanguage(self) -> str:
        return self._i18n.effective_language

    @Property("QVariantList", notify=languageChanged)
    def languageOptions(self) -> list[dict[str, str]]:
        return self._i18n.language_options()

    @Property("QVariantMap", notify=languageChanged)
    def i18n(self) -> dict[str, str]:
        return self._i18n.catalog_map()

    @Slot(str)
    def setLanguage(self, code: str) -> None:
        old_ready = self._i18n.tr("common.ready")
        old_new = self._i18n.tr("common.new_conversation")
        changed = self._i18n.set_language(code)
        new_cfg = self._i18n.configured_language
        if self._settings.language != new_cfg:
            self._settings.language = new_cfg
            save_settings(self._settings)
            self.settingsChanged.emit()
        if changed:
            if self._status_text == old_ready:
                self._set_status(self._i18n.tr("common.ready"))
            if self._current_session_title == old_new:
                self._current_session_title = self._i18n.tr("common.new_conversation")
                self.currentSessionChanged.emit()
            self.languageChanged.emit()

    @Slot(str, result=str)
    def trKey(self, key: str) -> str:
        return self._i18n.tr(key)

    @Property(str, notify=settingsChanged)
    def themeMode(self) -> str:
        return self._settings.theme_mode

    @Property(int, notify=settingsChanged)
    def uiZoom(self) -> int:
        return self._settings.ui_zoom

    @Property(float, notify=settingsChanged)
    def uiScale(self) -> float:
        return round(self._settings.ui_zoom / 100.0, 3)

    @Property(str, notify=agyVersionChanged)
    def agyVersion(self) -> str:
        return self._agy_version

    @Property(bool, notify=agyUpdateChanged)
    def agyUpdating(self) -> bool:
        return self._agy_updating

    @Property(str, notify=agyUpdateChanged)
    def agyUpdateStatus(self) -> str:
        return self._agy_update_status

    @Property(str, notify=agyUpdateChanged)
    def agyUpdateLog(self) -> str:
        return self._agy_update_log

    @Property(bool, notify=integrationsChanged)
    def integrationsInstalled(self) -> bool:
        return bool(self._integrations_status.get("installed", False))

    @Property("QStringList", notify=integrationsChanged)
    def integrationsMissing(self) -> list[str]:
        return list(self._integrations_status.get("missing") or [])

    @Property(bool, notify=integrationsChanged)
    def integrationsInstalling(self) -> bool:
        return self._integrations_installing

    @Property(bool, notify=integrationsChanged)
    def shouldPromptInstall(self) -> bool:
        return (not self.integrationsInstalled) and (not self._settings.install_prompt_dismissed)

    @Property(bool, notify=accountChanged)
    def accountSignedIn(self) -> bool:
        return self._account_signed_in

    @Property(str, notify=accountChanged)
    def accountEmail(self) -> str:
        return self._account_email

    @Property(bool, notify=accountChanged)
    def accountSwitching(self) -> bool:
        return self._account_switching

    @Property(str, notify=accountChanged)
    def accountStatus(self) -> str:
        return self._account_status

    @Property("QVariantList", notify=memoryChanged)
    def memoryEntries(self) -> list[dict[str, Any]]:
        return self._memory_entries

    @Property(int, notify=memoryChanged)
    def memoryTokenTotal(self) -> int:
        return self._memory_token_total

    @Property(str, notify=memoryChanged)
    def memoryStatus(self) -> str:
        return self._memory_status

    @Property(bool, notify=appUpdateChanged)
    def appUpdateReady(self) -> bool:
        return self._app_update_ready

    @Property(str, constant=True)
    def appVersion(self) -> str:
        return __version__

    @Property(str, constant=True)
    def desktopEnvironment(self) -> str:
        return self._desktop_env

    @Property(bool, constant=True)
    def isKdeDesktop(self) -> bool:
        return self._desktop_env == "kde"

    @Property(bool, constant=True)
    def isRunningAppImage(self) -> bool:
        return current_appimage_path() is not None

    @Property(bool, notify=appUpdateChanged)
    def appUpdateAvailable(self) -> bool:
        return self._app_update_available

    @Property(bool, notify=appUpdateChanged)
    def appUpdateDismissed(self) -> bool:
        return self._app_update_dismissed

    @Property(bool, notify=appUpdateChanged)
    def appUpdateChecking(self) -> bool:
        return self._app_update_checking

    @Property(bool, notify=appUpdateChanged)
    def appUpdateDownloading(self) -> bool:
        return self._app_update_downloading

    @Property(int, notify=appUpdateChanged)
    def appUpdateProgress(self) -> int:
        return self._app_update_progress

    @Property(str, notify=appUpdateChanged)
    def appUpdateVersion(self) -> str:
        return self._app_update_version

    @Property(str, notify=appUpdateChanged)
    def appUpdateStatus(self) -> str:
        return self._app_update_status

    @Property(str, notify=appUpdateChanged)
    def appUpdateHtmlUrl(self) -> str:
        return self._app_update_html_url

    @Property(str, notify=tierNameChanged)
    def tierName(self) -> str:
        return self._tier_name

    # ── Conversations / Sessions ──────────────────────────────────────────

    @Slot()
    def reconnect(self) -> None:
        self._acp.stop()
        self._acp = self._make_acp_client()
        self._connect_acp_async()

    @Slot()
    def refreshConversations(self) -> None:
        if not self._connected:
            return

        def worker() -> None:
            try:
                sessions = self._acp.session_list(timeout=20.0)
                self._sessionsListedSignal.emit(sessions)
            except AcpError as exc:
                self._toastSignal.emit("Erreur historique", str(exc))

        threading.Thread(target=worker, daemon=True, name="goomini-list").start()

    @Slot(object)
    def _handle_sessions_listed(self, sessions: list[dict[str, Any]]) -> None:
        norm = [
            {
                "id": str(s.get("sessionId", "")),
                "title": str(s.get("title") or s.get("sessionId", "")[:8]),
                "cwd": str(s.get("cwd") or ""),
                "updatedAt": str(s.get("updatedAt") or ""),
            }
            for s in sessions
            if s.get("sessionId") and str(s.get("sessionId", "")) not in self._deleted_session_ids
        ]
        self._conversations_model.set_items(norm)
        self._conversations_model.set_active(self._current_session_id)

    @Slot(str)
    def filterConversations(self, query: str) -> None:
        self._conversations_model.set_filter(query)

    @Slot()
    @Slot(str)
    def newConversation(self, cwd: str = "") -> None:
        self._snapshot_current_session()
        target_cwd = cwd.strip() or self._current_cwd or str(Path.home())
        target_path = Path(target_cwd).expanduser()
        if not target_path.exists():
            target_path = Path.home()
        resolved = str(target_path.resolve())
        self._current_cwd = resolved
        add_recent_project(self._settings, resolved)
        save_settings(self._settings)
        self.currentCwdChanged.emit()
        self.settingsChanged.emit()

        self._current_session_id = ""
        self._current_session_title = self._i18n.tr("common.new_conversation")
        self._active_assistant_row = -1
        self._last_stream_kind = ""
        self._loading_session = False
        self._replay_events = []
        self._messages_model.clear()
        self._conversations_model.set_active("")
        self.currentSessionChanged.emit()
        self.busyChanged.emit()
        self.queueChanged.emit()

        if not self._connected:
            return

        self._set_status("Création d'une session…")
        self._session_gen += 1
        gen = self._session_gen

        def worker() -> None:
            try:
                res = self._acp.session_new(resolved, timeout=25.0)
                self._sessionCreatedSignal.emit(res, f"{gen}\x00{resolved}")
            except AcpError as exc:
                self._sessionCreatedSignal.emit({"_error": str(exc)}, f"{gen}\x00{resolved}")

        threading.Thread(target=worker, daemon=True, name="goomini-new-sess").start()

    @Slot(object, str)
    def _handle_session_created(self, res: dict[str, Any], cwd_tagged: str) -> None:
        if "\x00" in cwd_tagged:
            gen_str, cwd = cwd_tagged.split("\x00", 1)
            if int(gen_str) != self._session_gen:
                return
        else:
            cwd = cwd_tagged
        if res.get("_error"):
            self._set_status(self._i18n.tr("common.ready"))
            self.errorToast.emit("Impossible de créer la session", str(res["_error"]))
            return
        self._apply_session_config(res)
        sid = str(res.get("sessionId", ""))
        self._current_session_id = sid
        self._current_session_title = self._i18n.tr("common.new_conversation")
        self._current_cwd = cwd
        self._active_assistant_row = -1
        self._last_stream_kind = ""
        self._loading_session = False
        self._replay_events = []
        self._messages_model.clear()
        self._conversations_model.set_active(sid)
        self.currentSessionChanged.emit()
        self.currentCwdChanged.emit()
        self.busyChanged.emit()
        self.queueChanged.emit()
        self._set_status(self._i18n.tr("common.ready"))
        self._apply_preferred_defaults_async(sid)

    def _apply_preferred_defaults_async(self, sid: str) -> None:
        if not sid or not self._connected:
            return
        desired = [
            ("model", self._settings.default_model),
            ("thought_level", self._settings.default_effort),
            ("mode", self._settings.default_mode),
        ]

        def worker() -> None:
            for cid, val in desired:
                if not val:
                    continue
                try:
                    self._acp.session_set_config_option(sid, cid, val, timeout=10.0)
                except AcpError:
                    if cid == "mode":
                        try:
                            self._acp.session_set_mode(sid, val, timeout=10.0)
                        except AcpError:
                            pass

        threading.Thread(target=worker, daemon=True, name="goomini-defaults").start()

    def _apply_session_config(self, res: dict[str, Any]) -> None:
        meta = (res.get("_meta") or {}).get("antigravity") or {}
        tier = meta.get("tier") or {}
        if tier.get("name") and tier["name"] != self._tier_name:
            self._tier_name = str(tier["name"])
            self.tierNameChanged.emit()

        for opt in res.get("configOptions") or []:
            oid = opt.get("id")
            options = opt.get("options") or []
            current = str(opt.get("currentValue", ""))
            if oid == "model" and options:
                self._model_options = [{"value": str(o.get("value", "")), "name": str(o.get("name", ""))} for o in options]
                # Prefer user's last-used model if saved; otherwise adopt server/Google default.
                if self._settings.default_model:
                    self._current_model = self._settings.default_model
                elif current:
                    self._current_model = current
            elif oid == "thought_level" and options:
                self._effort_options = [{"value": str(o.get("value", "")), "name": str(o.get("name", ""))} for o in options]
                if self._settings.default_effort:
                    self._current_effort = self._settings.default_effort
                elif current:
                    self._current_effort = current
            elif oid == "mode" and options:
                self._mode_options = [
                    {
                        "value": str(o.get("value", "")),
                        "name": str(o.get("name", "")),
                        "description": str(o.get("description", "")),
                    }
                    for o in options
                ]
                if self._settings.default_mode:
                    self._current_mode = self._settings.default_mode
                elif current:
                    self._current_mode = current
        self.configChanged.emit()

    @Slot(str)
    def openConversation(self, session_id: str) -> None:
        if not session_id or not self._connected:
            return
        if session_id == self._current_session_id and not self._loading_session:
            return

        # Preserve any running/queued session in memory — NEVER cancel on switch.
        self._snapshot_current_session()

        meta = next((c for c in self._conversations_model.raw_items() if c["id"] == session_id), None)
        cwd = (meta or {}).get("cwd") or self._current_cwd or str(Path.home())
        title = (meta or {}).get("title") or session_id[:8]
        self._session_gen += 1
        gen = self._session_gen
        self._stream_dirty_row = -1
        self._stream_flush_timer.stop()
        self._current_session_id = session_id
        self._current_session_title = title
        self._current_cwd = cwd
        self._conversations_model.set_active(session_id)

        # If this session is actively running or has queued turns in memory, restore live state instantly.
        live = self._session_states.get(session_id)
        if live and (live.get("busy") or live.get("queue")) and live.get("messages"):
            self._loading_session = False
            self._replay_events = []
            msgs = live["messages"]
            active_row = int(live.get("active_row", -1))
            if 0 <= active_row < len(msgs) and msgs[active_row].get("rawText"):
                msgs[active_row]["htmlText"] = self._render_markdown(msgs[active_row]["rawText"])
            self._messages_model.replace_all(msgs)
            self._active_assistant_row = active_row
            self._last_stream_kind = str(live.get("last_stream_kind", ""))
            self._busy = bool(live.get("busy", False))
            self.currentSessionChanged.emit()
            self.currentCwdChanged.emit()
            self.busyChanged.emit()
            self.queueChanged.emit()
            self._set_status(str(live.get("status") or ("Génération…" if self._busy else "Prêt")))
            self.scrollToBottom.emit()
            return

        self._messages_model.clear()
        self._active_assistant_row = -1
        self._last_stream_kind = ""
        self._busy = False
        self._loading_session = True
        self._replay_events = []
        self.currentSessionChanged.emit()
        self.currentCwdChanged.emit()
        self.busyChanged.emit()
        self.queueChanged.emit()
        self._set_status("Chargement de la conversation…")

        def worker() -> None:
            try:
                res = self._acp.session_load(session_id, cwd, timeout=30.0)
                self._sessionLoadedSignal.emit(res, f"{gen}\x00{session_id}")
            except AcpError:
                try:
                    res = self._acp.session_resume(session_id, cwd, timeout=30.0)
                    self._sessionLoadedSignal.emit(res, f"{gen}\x00{session_id}")
                except AcpError as exc2:
                    self._sessionLoadedSignal.emit({"_error": str(exc2)}, f"{gen}\x00{session_id}")

        threading.Thread(target=worker, daemon=True, name="goomini-load-sess").start()

    def _build_messages_from_replay(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Assemble replayed ACP session/update events into clean message dicts in O(N)."""
        built: list[dict[str, Any]] = []
        current_assistant: dict[str, Any] | None = None
        tc_index: dict[str, dict[str, Any]] = {}
        last_assistant_kind = ""
        show_thinking = self._settings.show_thinking_expanded

        def ensure_assistant() -> dict[str, Any]:
            nonlocal current_assistant, tc_index
            if current_assistant is None:
                current_assistant = {
                    "role": "assistant",
                    "rawText": "",
                    "htmlText": "",
                    "thought": "",
                    "thoughtExpanded": show_thinking,
                    "toolCalls": [],
                    "planSteps": [],
                    "questions": [],
                    "questionsAnswered": False,
                    "attachments": [],
                    "timestamp": "",
                    "streaming": False,
                }
                tc_index = {}
                built.append(current_assistant)
            return current_assistant

        for upd in events:
            kind = str(upd.get("sessionUpdate", ""))
            if kind == "user_message_chunk":
                content = upd.get("content") or {}
                text = str(content.get("text", "")) if isinstance(content, dict) else ""
                if text:
                    if built and built[-1]["role"] == "user" and current_assistant is None:
                        built[-1]["rawText"] += text
                    else:
                        current_assistant = None
                        tc_index = {}
                        last_assistant_kind = ""
                        built.append(
                            {
                                "role": "user",
                                "rawText": text,
                                "htmlText": "",
                                "thought": "",
                                "thoughtExpanded": False,
                                "toolCalls": [],
                                "planSteps": [],
                                "questions": [],
                                "questionsAnswered": False,
                                "attachments": [],
                                "timestamp": "",
                                "streaming": False,
                            }
                        )
            elif kind == "agent_message_chunk":
                content = upd.get("content") or {}
                text = str(content.get("text", "")) if isinstance(content, dict) else ""
                if text:
                    msg = ensure_assistant()
                    if (
                        msg["rawText"]
                        and last_assistant_kind not in ("", "agent_message_chunk")
                        and not msg["rawText"].endswith("\n")
                        and not text.startswith("\n")
                    ):
                        msg["rawText"] += "\n\n"
                    msg["rawText"] += text
                    last_assistant_kind = kind
            elif kind == "agent_thought_chunk":
                content = upd.get("content") or {}
                text = str(content.get("text", "")) if isinstance(content, dict) else ""
                if text:
                    msg = ensure_assistant()
                    if (
                        msg["thought"]
                        and last_assistant_kind not in ("", "agent_thought_chunk")
                        and not msg["thought"].endswith("\n")
                        and not text.startswith("\n")
                    ):
                        msg["thought"] += "\n\n"
                    msg["thought"] += text
                    last_assistant_kind = kind
            elif kind in ("tool_call", "tool_call_update", "plan"):
                last_assistant_kind = kind
                steps = extract_plan_steps(upd)
                if steps is not None:
                    msg = ensure_assistant()
                    msg["planSteps"] = steps
                    continue
                qs = extract_questions(upd)
                if qs is not None:
                    msg = ensure_assistant()
                    msg["questions"] = qs
                    continue
                if kind == "plan" or is_update_steps_call(upd) or is_ask_question_call(upd):
                    continue
                msg = ensure_assistant()
                tc_id = str(upd.get("toolCallId", ""))
                existing = tc_index.get(tc_id)
                updated = update_tool_call_entry(existing, upd)
                if existing is None:
                    tc_index[tc_id] = updated
                    msg["toolCalls"].append(updated)

        # Render Markdown ONCE per assistant message, and mark historical questions
        # as already answered whenever a later message exists in the conversation.
        last_idx = len(built) - 1
        for idx, msg in enumerate(built):
            if msg["role"] == "assistant" and msg["rawText"]:
                msg["htmlText"] = self._render_markdown(msg["rawText"])
            if msg.get("questions") and idx < last_idx:
                msg["questionsAnswered"] = True
        return built

    @Slot(object, str)
    def _handle_session_loaded(self, res: dict[str, Any], sid_tagged: str) -> None:
        if "\x00" in sid_tagged:
            gen_str, sid = sid_tagged.split("\x00", 1)
            if int(gen_str) != self._session_gen:
                return
        else:
            sid = sid_tagged
            if sid and sid != self._current_session_id:
                return
        events = self._replay_events
        self._replay_events = []
        self._loading_session = False

        if res.get("_error"):
            self._set_status("Erreur de chargement")
            self.errorToast.emit("Impossible de reprendre", str(res["_error"]))
            return

        if events:
            built = self._build_messages_from_replay(events)
            self._messages_model.replace_all(built)
        self._active_assistant_row = -1
        self._apply_session_config(res)
        self._apply_preferred_defaults_async(sid)
        self._set_status("Prêt")
        self.scrollToBottom.emit()

    @Slot()
    @Slot(str)
    def forkConversation(self, session_id: str = "") -> None:
        """Fork a saved conversation using native ACP `session/fork`."""
        target_sid = session_id.strip() or self._current_session_id
        if not target_sid or not self._connected:
            self.errorToast.emit("Fork impossible", "Aucune conversation active à forker.")
            return

        # Keep any running turn alive when switching to the forked branch.
        self._snapshot_current_session()
        meta = next((c for c in self._conversations_model.raw_items() if c["id"] == target_sid), None)
        cwd = (meta or {}).get("cwd") or self._current_cwd or str(Path.home())
        base_title = (meta or {}).get("title") or self._current_session_title or target_sid[:8]
        is_from_current = target_sid == self._current_session_id
        preserved_msgs = self._messages_model.snapshot() if is_from_current else []
        for m in preserved_msgs:
            m["streaming"] = False

        self._session_gen += 1
        gen = self._session_gen
        self._set_status("Création du fork…")

        def worker() -> None:
            try:
                res = self._acp.session_fork(target_sid, cwd, timeout=30.0)
                new_sid = str(res.get("sessionId", ""))
                fork_title = base_title if base_title.endswith("(fork)") else f"{base_title} (fork)"
                if new_sid:
                    rename_conversation(new_sid, fork_title)
                tag = f"{gen}\x00{cwd}\x00{'1' if is_from_current else '0'}"
                self._sessionForkedSignal.emit(
                    {"res": res, "messages": preserved_msgs},
                    tag,
                    fork_title,
                )
            except AcpError as exc:
                tag = f"{gen}\x00{cwd}\x00{'1' if is_from_current else '0'}"
                self._sessionForkedSignal.emit({"_error": str(exc)}, tag, "")

        threading.Thread(target=worker, daemon=True, name="goomini-fork-sess").start()

    @Slot(object, str, str)
    def _handle_session_forked(self, payload: dict[str, Any], tag: str, fork_title: str) -> None:
        parts = tag.split("\x00", 2)
        if len(parts) == 3:
            gen_str, cwd, from_current_flag = parts
            if int(gen_str) != self._session_gen:
                return
            is_from_current = from_current_flag == "1"
        else:
            cwd = self._current_cwd
            is_from_current = False

        if payload.get("_error"):
            self._set_status("Prêt")
            self.errorToast.emit("Fork échoué", str(payload["_error"]))
            return

        res = payload.get("res") or {}
        new_sid = str(res.get("sessionId", ""))
        if not new_sid:
            self._set_status("Prêt")
            self.errorToast.emit("Fork échoué", "ID de session invalide retourné par agy.")
            return

        self._apply_session_config(res)
        self._current_session_id = new_sid
        self._current_session_title = fork_title
        self._current_cwd = cwd
        self._active_assistant_row = -1
        self._last_stream_kind = ""
        self._loading_session = False
        self._replay_events = []

        if is_from_current and payload.get("messages"):
            self._messages_model.replace_all(list(payload["messages"]))
            self._conversations_model.set_active(new_sid)
            self.currentSessionChanged.emit()
            self.currentCwdChanged.emit()
            self.busyChanged.emit()
            self.queueChanged.emit()
            self._set_status("Prêt (fork)")
            self.scrollToBottom.emit()
        else:
            self.openConversation(new_sid)

        self._apply_preferred_defaults_async(new_sid)
        self.refreshConversations()
        self._toastSignal.emit("Conversation forkée", fork_title)

    @Slot(str)
    def deleteConversation(self, session_id: str) -> None:
        if not session_id:
            return
        self._deleted_session_ids.add(session_id)
        self._session_states.pop(session_id, None)
        self._conversations_model.remove_item(session_id)
        self._sync_conversation_badges()

        def worker() -> None:
            if self._connected:
                try:
                    self._acp.session_close(session_id, timeout=5.0)
                except AcpError:
                    pass
            ok, msg = delete_conversation(session_id, self._settings.agy_binary)
            if ok:
                self._toastSignal.emit("Conversation supprimée", session_id[:8])
            else:
                self._deleted_session_ids.discard(session_id)
                self._toastSignal.emit("Suppression échouée", msg)
            if self._connected:
                try:
                    sessions = self._acp.session_list(timeout=20.0)
                    self._sessionsListedSignal.emit(sessions)
                except AcpError:
                    pass

        threading.Thread(target=worker, daemon=True, name="goomini-del-sess").start()
        if session_id == self._current_session_id:
            self.newConversation()

    @Slot(str, str, result=bool)
    def renameConversation(self, session_id: str, new_title: str) -> bool:
        ok, res = rename_conversation(session_id, new_title)
        if not ok:
            self.errorToast.emit("Renommage impossible", res)
            return False
        self._conversations_model.rename_item(session_id, res)
        if session_id == self._current_session_id:
            self._current_session_title = res
            self.currentSessionChanged.emit()
        return True

    @Slot(str)
    def setProjectDirectory(self, path_or_url: str) -> None:
        local = QUrl(path_or_url).toLocalFile() if path_or_url.startswith("file://") else path_or_url
        if local and Path(local).is_dir():
            self.newConversation(local)

    # ── Model / Effort / Mode ─────────────────────────────────────────────

    def _set_config(self, config_id: str, value: str) -> None:
        if not value:
            return
        if config_id == "model":
            self._current_model = value
            self._settings.default_model = value
        elif config_id == "thought_level":
            self._current_effort = value
            self._settings.default_effort = value
        elif config_id == "mode":
            self._current_mode = value
            self._settings.default_mode = value
        save_settings(self._settings)
        self.configChanged.emit()
        self.settingsChanged.emit()

        sid = self._current_session_id
        if not sid or not self._connected:
            return

        def worker() -> None:
            try:
                self._acp.session_set_config_option(sid, config_id, value, timeout=15.0)
            except AcpError as exc:
                if config_id == "mode":
                    try:
                        self._acp.session_set_mode(sid, value, timeout=15.0)
                        return
                    except AcpError:
                        pass
                self._toastSignal.emit("Changement refusé", str(exc))

        threading.Thread(target=worker, daemon=True, name="goomini-cfg").start()

    @Slot(str)
    def setModel(self, value: str) -> None:
        self._set_config("model", value)

    @Slot(str)
    def setEffort(self, value: str) -> None:
        self._set_config("thought_level", value)

    @Slot(str)
    def setMode(self, value: str) -> None:
        self._set_config("mode", value)

    # ── Prompting, Queueing & Streaming ───────────────────────────────────

    def _enqueue_prompt(self, session_id: str, prompt_text: str, attachments: list[dict[str, str]]) -> dict[str, Any]:
        st = self._get_session_state(session_id)
        self._queue_seq += 1
        item = {
            "id": f"q{self._queue_seq}",
            "text": prompt_text,
            "attachments": list(attachments),
            "attachmentCount": len(attachments),
            "timestamp": datetime.now().strftime("%H:%M"),
        }
        st["queue"].append(item)
        self._sync_conversation_badges()
        if session_id == self._current_session_id:
            self.queueChanged.emit()
        return item

    @Slot(str)
    def sendPrompt(self, text: str) -> None:
        prompt_text = text.strip()
        if prompt_text.lower() == "/fork" and not self._attachments:
            self.forkConversation()
            return
        if not prompt_text and not self._attachments:
            return
        if not self._connected:
            self.errorToast.emit("Hors ligne", "Connexion à agy acp requise.")
            return

        attachments = list(self._attachments)
        self._attachments.clear()
        self.attachmentsChanged.emit()

        if not self._current_session_id:
            self._create_and_send(prompt_text, attachments, is_hud=False)
            return
        if self._is_session_busy(self._current_session_id):
            self._enqueue_prompt(self._current_session_id, prompt_text, attachments)
            return
        self._dispatch_prompt(self._current_session_id, prompt_text, attachments, is_hud=False)

    @Slot(str)
    def sendPromptImmediate(self, text: str) -> None:
        """Send a prompt immediately, pushing it straight into an active run if busy."""
        prompt_text = text.strip()
        if not prompt_text and not self._attachments:
            return
        if not self._connected:
            self.errorToast.emit("Hors ligne", "Connexion à agy acp requise.")
            return

        attachments = list(self._attachments)
        self._attachments.clear()
        self.attachmentsChanged.emit()

        if not self._current_session_id:
            self._create_and_send(prompt_text, attachments, is_hud=False)
            return
        is_busy = self._is_session_busy(self._current_session_id)
        self._dispatch_prompt(
            self._current_session_id,
            prompt_text,
            attachments,
            is_hud=False,
            immediate_push=is_busy,
        )

    @Slot(str)
    def pushQueuedNow(self, item_id: str) -> None:
        """Pop a queued message and push it immediately into the running session."""
        sid = self._current_session_id
        if not sid or not self._connected:
            return
        st = self._session_states.get(sid)
        if not st:
            return
        queue: list[dict[str, Any]] = st["queue"]
        idx = next((i for i, q in enumerate(queue) if q.get("id") == item_id), -1)
        if idx < 0:
            return
        item = queue.pop(idx)
        self.queueChanged.emit()
        self._sync_conversation_badges()
        self._dispatch_prompt(
            sid,
            str(item.get("text") or ""),
            list(item.get("attachments") or []),
            is_hud=False,
            immediate_push=bool(st.get("busy")),
        )

    @Slot(str)
    def removeQueuedMessage(self, item_id: str) -> None:
        sid = self._current_session_id
        st = self._session_states.get(sid) if sid else None
        if not st:
            return
        before = len(st["queue"])
        st["queue"] = [q for q in st["queue"] if q.get("id") != item_id]
        if len(st["queue"]) != before:
            self.queueChanged.emit()
            self._sync_conversation_badges()

    @Slot(str, result=str)
    def popQueuedToEditor(self, item_id: str) -> str:
        sid = self._current_session_id
        st = self._session_states.get(sid) if sid else None
        if not st:
            return ""
        queue: list[dict[str, Any]] = st["queue"]
        idx = next((i for i, q in enumerate(queue) if q.get("id") == item_id), -1)
        if idx < 0:
            return ""
        item = queue.pop(idx)
        for att in item.get("attachments") or []:
            if not any(a["path"] == att["path"] for a in self._attachments):
                self._attachments.append(att)
        if item.get("attachments"):
            self.attachmentsChanged.emit()
        self.queueChanged.emit()
        self._sync_conversation_badges()
        return str(item.get("text") or "")

    @Slot(str)
    def sendHudPrompt(self, text: str) -> None:
        prompt_text = text.strip()
        if prompt_text.lower() == "/fork" and not self._hud_attachments:
            self.forkConversation()
            return
        if not prompt_text and not self._hud_attachments:
            return
        if not self._connected:
            self._hud_status = "Hors ligne"
            self.hudStateChanged.emit()
            return
        attachments = list(self._hud_attachments)
        self._hud_attachments.clear()

        was_expanded = self._hud_expanded
        if was_expanded and self._current_session_id and self._is_session_busy(self._current_session_id):
            self._enqueue_prompt(self._current_session_id, prompt_text, attachments)
            self._hud_status = "Ajouté à la file d'attente"
            self.hudStateChanged.emit()
            return

        self._hud_response_raw = ""
        self._hud_response_html = ""
        self._hud_busy = True
        self._hud_expanded = True
        self._hud_status = "Réflexion…"
        self.hudStateChanged.emit()

        # Submitting from the compact quick bar always starts a fresh conversation
        # instead of hijacking the last conversation open in the main window.
        if (not was_expanded) or (not self._current_session_id):
            self._snapshot_current_session()
            self._current_session_id = ""
            self._current_session_title = "Nouvelle conversation"
            self._active_assistant_row = -1
            self._last_stream_kind = ""
            self._messages_model.clear()
            self._conversations_model.set_active("")
            self.currentSessionChanged.emit()
            self.busyChanged.emit()
            self.queueChanged.emit()
            self._create_and_send(prompt_text, attachments, is_hud=True)
        else:
            self._hud_session_id = self._current_session_id
            self._dispatch_prompt(self._current_session_id, prompt_text, attachments, is_hud=True)

    def _create_and_send(self, prompt_text: str, attachments: list[dict[str, str]], *, is_hud: bool) -> None:
        cwd = self._current_cwd or str(Path.home())
        self._session_gen += 1
        gen = self._session_gen

        def worker() -> None:
            try:
                res = self._acp.session_new(cwd, timeout=25.0)
                # Marshal session setup + prompt dispatch onto the GUI thread so
                # `_current_session_id` is set and `_messages_model` is populated
                # atomically (never cleared by a late queued `_handle_session_created`).
                self._sessionCreatedAndSendSignal.emit(res, f"{gen}\x00{cwd}", prompt_text, attachments, is_hud)
            except AcpError as exc:
                self._promptDoneSignal.emit("", {}, str(exc))

        threading.Thread(target=worker, daemon=True, name="goomini-create-send").start()

    @Slot(object, str, str, object, bool)
    def _handle_session_created_and_send(
        self,
        res: dict[str, Any],
        cwd_tagged: str,
        prompt_text: str,
        attachments: list[dict[str, str]],
        is_hud: bool,
    ) -> None:
        if "\x00" in cwd_tagged:
            gen_str, _ = cwd_tagged.split("\x00", 1)
            if int(gen_str) != self._session_gen:
                return
        self._handle_session_created(res, cwd_tagged)
        sid = str(res.get("sessionId", ""))
        if not sid:
            self._handle_prompt_done("", {}, "Session ACP invalide.")
            return
        if is_hud:
            self._hud_session_id = sid
        self._dispatch_prompt(sid, prompt_text, list(attachments or []), is_hud=is_hud)

    def _dispatch_prompt(
        self,
        session_id: str,
        prompt_text: str,
        attachments: list[dict[str, str]],
        *,
        is_hud: bool,
        immediate_push: bool = False,
    ) -> None:
        now_str = datetime.now().strftime("%H:%M")
        st = self._get_session_state(session_id)
        st["busy"] = True
        st["inflight"] = int(st.get("inflight", 0)) + 1
        st["cancelled"] = False
        st["status"] = "Envoi immédiat…" if immediate_push else "Génération…"

        is_current = session_id == self._current_session_id
        if is_current:
            if immediate_push and self._active_assistant_row >= 0:
                self._stream_flush_timer.stop()
                self._flush_stream_updates()
                self._messages_model.set_streaming(self._active_assistant_row, False)
            self._messages_model.mark_all_questions_answered()
            self._messages_model.append_message(
                "user",
                prompt_text or "(Pièce jointe)",
                attachments=attachments,
                timestamp=now_str,
            )
            self._active_assistant_row = self._messages_model.append_message(
                "assistant",
                "",
                thought_expanded=self._settings.show_thinking_expanded,
                timestamp=now_str,
                streaming=True,
            )
            if not self._current_session_title or self._current_session_title == self._i18n.tr("common.new_conversation"):
                snippet = (prompt_text or "Pièce jointe").splitlines()[0][:56]
                self._current_session_title = snippet
                self.currentSessionChanged.emit()

            self._busy = True
            self._last_stream_kind = ""
            st["active_row"] = self._active_assistant_row
            st["last_stream_kind"] = ""
            self._hud_turn_active = is_hud
            if is_hud:
                self._hud_session_id = session_id
                self._hud_busy = True
                self._hud_status = "Génération…"
                self.hudStateChanged.emit()
            self.busyChanged.emit()
            self._set_status(st["status"])
            self.scrollToBottom.emit()
        else:
            msgs: list[dict[str, Any]] = st["messages"]
            if immediate_push and 0 <= st["active_row"] < len(msgs):
                msgs[st["active_row"]]["streaming"] = False
            for m in msgs:
                if m.get("questions"):
                    m["questionsAnswered"] = True
            msgs.append(
                {
                    "role": "user",
                    "rawText": prompt_text or "(Pièce jointe)",
                    "htmlText": "",
                    "thought": "",
                    "thoughtExpanded": False,
                    "toolCalls": [],
                    "planSteps": [],
                    "questions": [],
                    "questionsAnswered": False,
                    "attachments": list(attachments),
                    "timestamp": now_str,
                    "streaming": False,
                }
            )
            msgs.append(
                {
                    "role": "assistant",
                    "rawText": "",
                    "htmlText": "",
                    "thought": "",
                    "thoughtExpanded": self._settings.show_thinking_expanded,
                    "toolCalls": [],
                    "planSteps": [],
                    "questions": [],
                    "questionsAnswered": False,
                    "attachments": [],
                    "timestamp": now_str,
                    "streaming": True,
                }
            )
            st["active_row"] = len(msgs) - 1
            st["last_stream_kind"] = ""

        self._sync_conversation_badges()

        blocks: list[dict[str, Any]] = []
        for att in attachments:
            blocks.append(encode_file_to_acp_block(att["path"]))
        if prompt_text:
            blocks.append({"type": "text", "text": prompt_text})

        def worker() -> None:
            try:
                res = self._acp.session_prompt(session_id, blocks, timeout=0.0)
                self._promptDoneSignal.emit(session_id, res, "")
            except AcpError as exc:
                self._promptDoneSignal.emit(session_id, {}, str(exc))

        threading.Thread(target=worker, daemon=True, name="goomini-prompt").start()

    @Slot()
    def cancelPrompt(self) -> None:
        sid = self._current_session_id
        if sid and self._connected:
            st = self._session_states.get(sid)
            if st is not None:
                st["cancelled"] = True
                st["status"] = "Annulation…"
            try:
                self._acp.session_cancel(sid)
            except AcpError:
                pass
        self._permission_queue = [p for p in self._permission_queue if p.get("sessionId") != sid]
        self.pendingPermissionChanged.emit()
        self._set_status("Annulation…")

    @Slot()
    def _flush_stream_updates(self) -> None:
        if self._stream_dirty_row >= 0:
            row = self._stream_dirty_row
            self._stream_dirty_row = -1
            self._messages_model.flush_row_markdown(row)
        if self._hud_turn_active and self._hud_response_raw:
            self._hud_response_html = self._render_markdown(self._hud_response_raw)
            self.hudStateChanged.emit()
        if self._stream_scroll_pending:
            self._stream_scroll_pending = False
            self.scrollToBottom.emit()

    def _apply_background_update(self, st: dict[str, Any], update: dict[str, Any]) -> None:
        """Apply an ACP session/update to a background running session without touching visible UI."""
        kind = str(update.get("sessionUpdate", ""))
        msgs: list[dict[str, Any]] = st["messages"]

        def ensure_row() -> dict[str, Any]:
            row = int(st.get("active_row", -1))
            if not (0 <= row < len(msgs)):
                msgs.append(
                    {
                        "role": "assistant",
                        "rawText": "",
                        "htmlText": "",
                        "thought": "",
                        "thoughtExpanded": self._settings.show_thinking_expanded,
                        "toolCalls": [],
                        "planSteps": [],
                        "questions": [],
                        "questionsAnswered": False,
                        "attachments": [],
                        "timestamp": "",
                        "streaming": True,
                    }
                )
                row = len(msgs) - 1
                st["active_row"] = row
            return msgs[row]

        if kind == "agent_message_chunk":
            content = update.get("content") or {}
            text = str(content.get("text", "")) if isinstance(content, dict) else ""
            if text:
                msg = ensure_row()
                if (
                    msg["rawText"]
                    and st.get("last_stream_kind") not in ("", "agent_message_chunk")
                    and not msg["rawText"].endswith("\n")
                    and not text.startswith("\n")
                ):
                    msg["rawText"] += "\n\n"
                msg["rawText"] += text
                st["last_stream_kind"] = kind
        elif kind == "agent_thought_chunk":
            content = update.get("content") or {}
            text = str(content.get("text", "")) if isinstance(content, dict) else ""
            if text:
                msg = ensure_row()
                msg["thought"] += text
                st["last_stream_kind"] = kind
        elif kind in ("tool_call", "tool_call_update", "plan"):
            st["last_stream_kind"] = kind
            steps = extract_plan_steps(update)
            if steps is not None:
                msg = ensure_row()
                msg["planSteps"] = steps
                in_prog = next((s["title"] for s in steps if s.get("status") == "in_progress"), "")
                if in_prog:
                    st["status"] = in_prog
                return
            qs = extract_questions(update)
            if qs is not None:
                msg = ensure_row()
                msg["questions"] = qs
                return
            if kind == "plan" or is_update_steps_call(update) or is_ask_question_call(update):
                return
            msg = ensure_row()
            tc_id = str(update.get("toolCallId", ""))
            calls: list[dict[str, Any]] = msg["toolCalls"]
            existing = next((c for c in calls if c.get("id") == tc_id), None)
            updated = update_tool_call_entry(existing, update)
            if existing is None:
                calls.append(updated)
            title = str(update.get("title") or "")
            if title:
                st["status"] = f"Outil : {title.splitlines()[0][:80]}"

    @Slot(str, object)
    def _handle_acp_update(self, session_id: str, update: dict[str, Any]) -> None:
        if session_id and self._current_session_id and session_id != self._current_session_id:
            bg = self._session_states.get(session_id)
            if bg and bg.get("busy"):
                self._apply_background_update(bg, update)
            return

        # Batch all replayed notifications during session/load (avoids O(N²) QML churn)
        if self._loading_session:
            self._replay_events.append(update)
            return

        kind = str(update.get("sessionUpdate", ""))

        if kind == "user_message_chunk" and not self._is_session_busy(self._current_session_id):
            content = update.get("content") or {}
            text = str(content.get("text", "")) if isinstance(content, dict) else ""
            if text:
                self._active_assistant_row = -1
                self._messages_model.append_message("user", text)
            return

        if kind in ("agent_message_chunk", "agent_thought_chunk"):
            if self._active_assistant_row < 0:
                self._active_assistant_row = self._messages_model.append_message(
                    "assistant",
                    "",
                    thought_expanded=self._settings.show_thinking_expanded,
                    streaming=True,
                )
            content = update.get("content") or {}
            text = str(content.get("text", "")) if isinstance(content, dict) else ""
            if not text:
                return
            if kind == "agent_message_chunk":
                existing = self._messages_model.raw_text(self._active_assistant_row)
                if (
                    existing
                    and self._last_stream_kind not in ("", "agent_message_chunk")
                    and not existing.endswith("\n")
                    and not text.startswith("\n")
                ):
                    text = "\n\n" + text
                self._messages_model.append_text_chunk(self._active_assistant_row, text, render=False)
                self._stream_dirty_row = self._active_assistant_row
                if self._hud_turn_active:
                    self._hud_response_raw += text
                self._last_stream_kind = kind
            else:
                self._messages_model.append_thought_chunk(self._active_assistant_row, text, emit_signal=False)
                self._stream_dirty_row = self._active_assistant_row
                self._last_stream_kind = kind
                if self._hud_turn_active and not self._hud_response_raw:
                    self._hud_status = "Réflexion en cours…"
                    self.hudStateChanged.emit()
            self._stream_scroll_pending = True
            if not self._stream_flush_timer.isActive():
                self._stream_flush_timer.start()
            return

        if kind in ("tool_call", "tool_call_update", "plan"):
            self._last_stream_kind = kind
            steps = extract_plan_steps(update)
            if steps is not None:
                if self._active_assistant_row < 0:
                    self._active_assistant_row = self._messages_model.append_message("assistant", "", streaming=True)
                self._active_plan = steps
                self._messages_model.set_plan_steps(self._active_assistant_row, steps)
                in_prog = next((s["title"] for s in steps if s.get("status") == "in_progress"), "")
                if in_prog:
                    self._set_status(in_prog)
                    if self._hud_turn_active:
                        self._hud_status = in_prog
                        self.hudStateChanged.emit()
                self._stream_scroll_pending = True
                if not self._stream_flush_timer.isActive():
                    self._stream_flush_timer.start()
                return
            qs = extract_questions(update)
            if qs is not None:
                if self._active_assistant_row < 0:
                    self._active_assistant_row = self._messages_model.append_message("assistant", "", streaming=True)
                self._messages_model.set_questions(self._active_assistant_row, qs)
                self._set_status("En attente de votre réponse…")
                self._stream_scroll_pending = True
                if not self._stream_flush_timer.isActive():
                    self._stream_flush_timer.start()
                return
            if kind == "plan" or is_update_steps_call(update) or is_ask_question_call(update):
                return
            if self._active_assistant_row < 0:
                self._active_assistant_row = self._messages_model.append_message("assistant", "", streaming=True)
            self._messages_model.upsert_tool_call(self._active_assistant_row, update)
            title = str(update.get("title") or "")
            if title:
                first_line = title.splitlines()[0][:80]
                self._set_status(f"Outil : {first_line}")
                if self._hud_turn_active:
                    self._hud_status = f"Outil : {first_line}"
                    self.hudStateChanged.emit()
            self._stream_scroll_pending = True
            if not self._stream_flush_timer.isActive():
                self._stream_flush_timer.start()
            return

        if kind == "current_mode_update":
            mode_id = str(update.get("currentModeId", ""))
            if mode_id:
                self._current_mode = mode_id
                self.configChanged.emit()
            return

        if kind == "session_info_update":
            title = str(update.get("title", ""))
            if title and session_id == self._current_session_id:
                self._current_session_title = title
                self.currentSessionChanged.emit()
            return

    @Slot(str, object, str)
    def _handle_prompt_done(self, session_id: str, res: dict[str, Any], error: str) -> None:
        st = self._session_states.get(session_id)
        if st is not None:
            st["inflight"] = max(0, int(st.get("inflight", 1)) - 1)
            if st["inflight"] > 0:
                # Another immediate-pushed prompt is still running in this session.
                return
            st["busy"] = False

        is_current = (not session_id) or (session_id == self._current_session_id)
        was_hud = self._hud_turn_active and (not session_id or session_id == self._hud_session_id)
        preview = ""

        if is_current:
            self._stream_flush_timer.stop()
            self._flush_stream_updates()
            if self._active_assistant_row >= 0:
                self._messages_model.set_streaming(self._active_assistant_row, False)
                if error:
                    self._messages_model.append_text_chunk(self._active_assistant_row, f"\n\n> **Erreur :** {error}")
                preview = self._messages_model.raw_text(self._active_assistant_row)[:140]
            self._busy = False
            self._last_stream_kind = ""
            if was_hud:
                self._hud_turn_active = False
                self._hud_busy = False
                self._hud_status = f"Erreur : {error}" if error else "Terminé"
                self.hudStateChanged.emit()
            self.busyChanged.emit()
            self._set_status(self._i18n.tr("common.ready") if not error else self._i18n.tr("common.error"))
        elif st is not None:
            msgs = st["messages"]
            row = int(st.get("active_row", -1))
            if 0 <= row < len(msgs):
                msgs[row]["streaming"] = False
                if error:
                    msgs[row]["rawText"] += f"\n\n> **Erreur :** {error}"
                if msgs[row].get("rawText"):
                    msgs[row]["htmlText"] = self._render_markdown(msgs[row]["rawText"])
                preview = str(msgs[row].get("rawText") or "")[:140]
            st["status"] = "Erreur" if error else "Prêt"
            st["last_stream_kind"] = ""

        # Auto-drain next queued message for this session unless cancelled or errored
        if st is not None and st.get("queue") and not st.get("cancelled") and not error:
            nxt = st["queue"].pop(0)
            if is_current:
                self.queueChanged.emit()
            self._dispatch_prompt(
                session_id,
                str(nxt.get("text") or ""),
                list(nxt.get("attachments") or []),
                is_hud=False,
            )
            return

        # Prune finished idle background session state so reopening loads fresh from disk
        if st is not None and not is_current and not st.get("busy") and not st.get("queue"):
            self._session_states.pop(session_id, None)

        self._sync_conversation_badges()

        if self._settings.notifications and self._settings.notify_on_finish and (not self._main_window_active or not is_current) and not was_hud:
            notify(
                self._i18n.tr("notify.response_ready"),
                error or preview or self._i18n.tr("notify.task_done"),
                urgency="normal",
                on_click=lambda sid=session_id: self._open_from_notification(sid),
            )

        self.refreshConversations()
        self.refreshUsage()

    def _open_from_notification(self, session_id: str = "") -> None:
        """Reopen the main window (and focus the related conversation if any) on notification click."""
        self.requestShowMain.emit()
        if session_id and session_id != self._current_session_id and session_id not in self._deleted_session_ids:
            self.openConversation(session_id)

    # ── Permissions ───────────────────────────────────────────────────────

    @Slot(object, object)
    def _handle_acp_permission(self, req_id: Any, params: dict[str, Any]) -> None:
        subject = params.get("subject") or {}
        tool_call = subject.get("toolCall") if isinstance(subject, dict) else {}
        if not tool_call:
            tool_call = params.get("toolCall") or {}
        entry = {
            "reqId": req_id,
            "sessionId": str(params.get("sessionId", "")),
            "title": str(params.get("title") or tool_call.get("title") or "Autorisation requise"),
            "description": str(params.get("description") or ""),
            "kind": str(tool_call.get("kind") or "execute"),
            "options": [
                {
                    "optionId": str(o.get("optionId", "")),
                    "name": str(o.get("name", "")),
                    "kind": str(o.get("kind", "")),
                }
                for o in (params.get("options") or [])
                if isinstance(o, dict)
            ],
        }
        self._permission_queue.append(entry)
        self.pendingPermissionChanged.emit()
        self._set_status("En attente d'autorisation…")
        if self._settings.notifications and self._settings.notify_on_permission:
            notify(
                self._i18n.tr("notify.permission_required"),
                entry["title"],
                urgency="critical",
                timeout_ms=10000,
                on_click=lambda sid=entry["sessionId"]: self._open_from_notification(sid),
            )
        if not self._main_window_active and not self._hud_turn_active:
            self.requestShowMain.emit()

    @Slot(str)
    def respondPermission(self, option_id: str) -> None:
        if not self._permission_queue:
            return
        entry = self._permission_queue.pop(0)
        self.pendingPermissionChanged.emit()
        try:
            self._acp.reply_permission(entry["reqId"], option_id or None)
        except AcpError as exc:
            self.errorToast.emit("Erreur permission", str(exc))
        if not self._permission_queue and self._busy:
            self._set_status("Génération…")

    # ── Message utilities ─────────────────────────────────────────────────

    @Slot(int)
    def toggleThought(self, row: int) -> None:
        self._messages_model.toggle_thought(row)

    @Slot(int, object, result=bool)
    def submitQuestionAnswers(self, row: int, answers: list[Any]) -> bool:
        """Send structured answers selected in QuestionCard back to the active conversation."""
        formatted = format_question_answers(list(answers or []))
        if not formatted:
            return False
        self._messages_model.mark_questions_answered(row, True)
        if self._is_session_busy(self._current_session_id):
            self.sendPromptImmediate(formatted)
        else:
            self.sendPrompt(formatted)
        return True

    @Slot(int)
    def copyMessage(self, row: int) -> None:
        text = self._messages_model.raw_text(row)
        if text:
            self._write_clipboard_safe(text)

    @Slot(str)
    def copyText(self, text: str) -> None:
        if text:
            self._write_clipboard_safe(text)

    # ── Attachments, Clipboard, Spectacle, Voice ──────────────────────────

    def _add_attachment_path(self, path_str: str, *, target: str = "main") -> None:
        local = QUrl(path_str).toLocalFile() if path_str.startswith("file://") else path_str
        p = Path(local).expanduser()
        if not p.exists():
            return
        kind = "dir" if p.is_dir() else (
            "image" if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"}
            else "audio" if p.suffix.lower() in {".wav", ".mp3", ".ogg", ".flac"}
            else "file"
        )
        item = {"path": str(p.resolve()), "name": p.name or str(p), "kind": kind}
        bucket = self._hud_attachments if target == "hud" else self._attachments
        if not any(a["path"] == item["path"] for a in bucket):
            bucket.append(item)
            if target == "hud":
                self.hudStateChanged.emit()
            else:
                self.attachmentsChanged.emit()

    @Slot(str)
    def addAttachment(self, path_or_url: str) -> None:
        self._add_attachment_path(path_or_url, target="main")

    @Slot(str)
    def addHudAttachment(self, path_or_url: str) -> None:
        self._add_attachment_path(path_or_url, target="hud")

    @Slot(int)
    def removeAttachment(self, index: int) -> None:
        if 0 <= index < len(self._attachments):
            self._attachments.pop(index)
            self.attachmentsChanged.emit()

    @Slot(int)
    def removeHudAttachment(self, index: int) -> None:
        if 0 <= index < len(self._hud_attachments):
            self._hud_attachments.pop(index)
            self.hudStateChanged.emit()

    @Slot(str, result=bool)
    def pasteImageFromClipboard(self, target: str = "main") -> bool:
        """If the clipboard contains an image, attach it and return True so Ctrl+V consumes it."""
        # Fast path via Qt clipboard (works under both Wayland and X11)
        try:
            import tempfile
            from PySide6.QtGui import QGuiApplication

            cb = QGuiApplication.clipboard()
            md = cb.mimeData() if cb is not None else None
            if md is not None and md.hasImage():
                img = cb.image()
                if not img.isNull():
                    fd = tempfile.NamedTemporaryFile(prefix="goomini-clip-", suffix=".png", delete=False)
                    path = fd.name
                    fd.close()
                    if img.save(path, "PNG"):
                        self._add_attachment_path(path, target=target)
                        return True
                    Path(path).unlink(missing_ok=True)
        except Exception:
            pass

        # Fallback via wl-paste for Wayland image MIME types Qt might skip
        clip = read_clipboard_image()
        if clip and clip.get("path"):
            self._add_attachment_path(clip["path"], target=target)
            return True
        return False

    @Slot(str)
    def attachClipboard(self, target: str = "main") -> None:
        # 1. Cross-desktop Qt clipboard first (works on GNOME Wayland, KDE Wayland, and X11 without wl-clipboard)
        if self.pasteImageFromClipboard(target):
            return
        try:
            import tempfile
            from PySide6.QtGui import QGuiApplication

            cb = QGuiApplication.clipboard()
            qt_text = str(cb.text() or "") if cb is not None else ""
            if qt_text.strip():
                fd = tempfile.NamedTemporaryFile(prefix="goomini-clip-", suffix=".txt", delete=False, mode="w", encoding="utf-8")
                with fd:
                    fd.write(qt_text)
                self._add_attachment_path(fd.name, target=target)
                return
        except Exception:
            pass

        # 2. Wayland wl-paste fallback
        clip = read_clipboard()
        kind = clip.get("kind")
        if kind == "image":
            self._add_attachment_path(clip["path"], target=target)
        elif kind == "text":
            import tempfile

            fd = tempfile.NamedTemporaryFile(prefix="goomini-clip-", suffix=".txt", delete=False, mode="w", encoding="utf-8")
            with fd:
                fd.write(clip["text"])
            self._add_attachment_path(fd.name, target=target)
        else:
            self.errorToast.emit(self._i18n.tr("common.clipboard"), "Aucun texte ni image détecté.")

    @Slot(str, str)
    def captureScreenshot(self, mode: str = "region", target: str = "main") -> None:
        is_hud = target == "hud"
        if is_hud:
            self.requestHideHud.emit()

        def worker() -> None:
            time.sleep(0.18)
            path, err = capture_screenshot(mode)
            self._screenshotDoneSignal.emit(path or "", err, is_hud)

        threading.Thread(target=worker, daemon=True, name="goomini-shot").start()

    @Slot(str, str, bool)
    def _handle_screenshot_done(self, path: str, err: str, is_hud: bool) -> None:
        if path:
            self._add_attachment_path(path, target="hud" if is_hud else "main")
        elif err:
            self.errorToast.emit("Capture", err)
        if is_hud:
            self.requestShowHud.emit()
        else:
            self.requestShowMain.emit()

    @Slot(str)
    def toggleVoiceRecording(self, target: str = "main") -> None:
        if self._recording:
            path = self._recorder.stop()
            self._rec_timer.stop()
            self._recording = False
            self._recording_seconds = 0
            rec_target = self._recording_target
            self.recordingChanged.emit()
            if path:
                self._add_attachment_path(path, target=rec_target)
            else:
                self.errorToast.emit("Audio vide", "Aucun son enregistré.")
        else:
            self._recording_target = target
            self._recorder.sample_rate = self._settings.audio_sample_rate
            ok, err = self._recorder.start()
            if ok:
                self._recording = True
                self._recording_seconds = 0
                self._rec_timer.start()
                self.recordingChanged.emit()
            else:
                self.errorToast.emit("Micro indisponible", err)

    @Slot()
    def cancelVoiceRecording(self) -> None:
        if self._recording:
            self._recorder.cancel()
            self._rec_timer.stop()
            self._recording = False
            self._recording_seconds = 0
            self.recordingChanged.emit()

    def _on_rec_tick(self) -> None:
        self._recording_seconds += 1
        self.recordingChanged.emit()

    # ── HUD helpers ───────────────────────────────────────────────────────

    @Slot(bool)
    def setHudExpanded(self, expanded: bool) -> None:
        val = bool(expanded)
        if self._hud_expanded != val:
            self._hud_expanded = val
            self.hudStateChanged.emit()
            if val:
                self.scrollToBottom.emit()

    @Slot()
    def toggleHudExpanded(self) -> None:
        self.setHudExpanded(not self._hud_expanded)

    @Slot()
    def openHudNewConversation(self) -> None:
        self._hud_response_raw = ""
        self._hud_response_html = ""
        self._hud_status = ""
        self._hud_attachments.clear()
        self._hud_expanded = False
        self.hudStateChanged.emit()
        self.newConversation()
        self.requestShowHud.emit()

    @Slot()
    def clearHud(self) -> None:
        self._hud_response_raw = ""
        self._hud_response_html = ""
        self._hud_status = ""
        self._hud_attachments.clear()
        self.hudStateChanged.emit()

    @Slot()
    def promoteHudToMain(self) -> None:
        self.requestHideHud.emit()
        self.requestShowMain.emit()
        self.scrollToBottom.emit()

    @Slot()
    def demoteMainToHud(self) -> None:
        self._hud_expanded = True
        self.hudStateChanged.emit()
        self.requestHideMain.emit()
        self.requestShowHud.emit()
        self.scrollToBottom.emit()

    # ── agy-cli self-update ───────────────────────────────────────────────

    @Slot()
    def updateAgy(self) -> None:
        if self._agy_updating:
            return
        self._agy_updating = True
        self._agy_update_status = "Mise à jour d'agy-cli en cours…"
        self._agy_update_log = ""
        self.agyUpdateChanged.emit()

        agy_bin = self._settings.agy_binary

        def worker() -> None:
            ok, output = run_agy_update(
                agy_bin,
                timeout=180.0,
                on_line=lambda line: self._agyUpdateLineSignal.emit(line),
            )
            self._agyUpdateDoneSignal.emit(ok, output)

        threading.Thread(target=worker, daemon=True, name="goomini-agy-update").start()

    @Slot(str)
    def _handle_agy_update_line(self, line: str) -> None:
        if self._agy_update_log:
            self._agy_update_log += "\n" + line
        else:
            self._agy_update_log = line
        # Keep the log reasonably sized
        if len(self._agy_update_log) > 12000:
            self._agy_update_log = self._agy_update_log[-12000:]
        self.agyUpdateChanged.emit()

    @Slot(bool, str)
    def _handle_agy_update_done(self, ok: bool, output: str) -> None:
        self._agy_updating = False
        if not self._agy_update_log and output:
            self._agy_update_log = output
        if ok:
            self._agy_update_status = "agy-cli est à jour."
            self.agyUpdateChanged.emit()
            self._fetch_version_and_models_async()
            self.errorToast.emit("agy-cli mis à jour", "Reconnexion ACP recommandée si une nouvelle version a été installée.")
            if not self._busy:
                self.reconnect()
        else:
            self._agy_update_status = "Échec de la mise à jour d'agy-cli."
            self.agyUpdateChanged.emit()
            self.errorToast.emit("Erreur mise à jour agy", output[:160] or "Voir les journaux dans Paramètres.")

    # ── KDE integrations installer ────────────────────────────────────────

    @Slot()
    def refreshIntegrationsStatus(self) -> None:
        self._integrations_status = check_integrations_status()
        self.integrationsChanged.emit()

    @Slot()
    def dismissInstallPrompt(self) -> None:
        self._settings.install_prompt_dismissed = True
        save_settings(self._settings)
        self.settingsChanged.emit()
        self.integrationsChanged.emit()

    @Slot()
    def installIntegrations(self) -> None:
        if self._integrations_installing:
            return
        self._integrations_installing = True
        self.integrationsChanged.emit()

        def worker() -> None:
            ok, msg = install_integrations()
            self._integrationsDoneSignal.emit(ok, msg)

        threading.Thread(target=worker, daemon=True, name="goomini-install").start()

    @Slot(bool, str)
    def _handle_integrations_done(self, ok: bool, msg: str) -> None:
        self._integrations_installing = False
        self._integrations_status = check_integrations_status()
        if ok:
            self._settings.install_prompt_dismissed = False
            save_settings(self._settings)
            self.settingsChanged.emit()
            if self._desktop_env == "kde":
                self.errorToast.emit(
                    "Intégration KDE installée",
                    "Raccourcis (Meta+Shift+G / Meta+Ctrl+G), KRunner, Dolphin et Plasmoid prêts !",
                )
            elif self._desktop_env == "gnome":
                self.errorToast.emit(
                    "Intégration GNOME installée",
                    "Raccourcis (Meta+Shift+G / Meta+Ctrl+G), scripts Nautilus et service systemd prêts !",
                )
            else:
                self.errorToast.emit(
                    "Intégration bureau installée",
                    "Lanceur, icône, entrées d'application et service systemd --user installés !",
                )
        else:
            self.errorToast.emit("Installation incomplète", msg[:200])
        self.integrationsChanged.emit()

    # ── Account switching (official agy login/logout) ─────────────────────

    @Slot()
    def refreshAccount(self) -> None:
        agy_bin = self._settings.agy_binary

        def worker() -> None:
            ok, email, raw = fetch_auth_status(agy_bin)
            self._accountUpdatedSignal.emit(ok, email, raw)

        threading.Thread(target=worker, daemon=True, name="goomini-auth-status").start()

    @Slot(bool, str, str)
    def _handle_account_updated(self, signed_in: bool, email: str, raw: str) -> None:
        self._account_signed_in = signed_in
        self._account_email = email
        if not self._account_switching:
            self._account_status = f"Connecté : {email}" if email else ("Connecté" if signed_in else "Non connecté")
        self.accountChanged.emit()

    @Slot()
    def switchAccount(self) -> None:
        if self._account_switching:
            return
        if self._busy:
            self.cancelPrompt()
        self._account_switching = True
        self._account_status = "Déconnexion du compte actuel…"
        self.accountChanged.emit()
        self._set_status("Changement de compte…")

        agy_bin = self._settings.agy_binary

        def worker() -> None:
            logout_agy(agy_bin)
            self._accountUpdatedSignal.emit(False, "", "Connexion en cours…")
            ok, out = login_agy(
                agy_bin,
                timeout=180.0,
                on_line=lambda line: self._accountLineSignal.emit(line),
            )
            signed_in, email, _raw = fetch_auth_status(agy_bin)
            self._accountSwitchDoneSignal.emit(ok and signed_in, email, out)

        threading.Thread(target=worker, daemon=True, name="goomini-switch-account").start()

    @Slot(str)
    def _handle_account_line(self, line: str) -> None:
        clean = line.strip()
        if clean:
            self._account_status = clean[:160]
            self.accountChanged.emit()

    @Slot()
    def logoutAccount(self) -> None:
        if self._account_switching:
            return
        if self._busy:
            self.cancelPrompt()
        self._account_switching = True
        self._account_status = "Déconnexion…"
        self.accountChanged.emit()
        agy_bin = self._settings.agy_binary

        def worker() -> None:
            ok, out = logout_agy(agy_bin)
            self._accountSwitchDoneSignal.emit(False, "", "Déconnecté." if ok else out)

        threading.Thread(target=worker, daemon=True, name="goomini-logout").start()

    @Slot(bool, str, str)
    def _handle_account_switch_done(self, ok: bool, email: str, out: str) -> None:
        self._account_switching = False
        self._account_signed_in = ok
        self._account_email = email
        if ok:
            self._account_status = f"Connecté : {email}" if email else "Connecté"
            self.accountChanged.emit()
            self.errorToast.emit("Compte mis à jour", self._account_status)
            self._tier_name = ""
            self.tierNameChanged.emit()
            self.reconnect()
            self.refreshUsage()
            self._fetch_version_and_models_async()
        else:
            self._account_status = out[:160] or "Non connecté"
            self.accountChanged.emit()
            self._acp.stop()
            self._connected = False
            self.connectedChanged.emit()
            self._set_status("Non connecté")
            self.errorToast.emit("Compte Google", self._account_status)

    # ── Memory / rules / knowledge manager ────────────────────────────────

    @Slot()
    def refreshMemory(self) -> None:
        self._memory_entries = list_memory_entries(self._current_cwd)
        self._memory_token_total = sum(int(e.get("tokenEstimate", 0)) for e in self._memory_entries)
        self.memoryChanged.emit()

    @Slot(str, str, str, str, str, bool, result=bool)
    def saveMemoryEntry(
        self,
        path: str,
        body: str,
        trigger: str,
        description: str,
        globs: str,
        requires_frontmatter: bool,
    ) -> bool:
        ok, res = save_memory_entry(
            path,
            body,
            trigger=trigger,
            description=description,
            globs=globs,
            requires_frontmatter=requires_frontmatter,
            allowed_roots=allowed_memory_roots(self._current_cwd),
        )
        if ok:
            self._memory_status = f"Enregistré : {Path(res).name}"
            self.refreshMemory()
            return True
        self._memory_status = f"Erreur : {res}"
        self.memoryChanged.emit()
        self.errorToast.emit("Mémoire — Erreur", res)
        return False

    @Slot(str, str, str, str, str, str, str, result=str)
    def createMemoryEntry(
        self,
        scope: str,
        kind: str,
        name: str,
        trigger: str,
        description: str,
        globs: str,
        body: str,
    ) -> str:
        ok, path, msg = create_memory_entry(
            scope,
            kind,
            name,
            self._current_cwd,
            trigger=trigger,
            description=description,
            globs=globs,
            body=body,
        )
        self._memory_status = msg
        if ok:
            self.refreshMemory()
            return path
        self.memoryChanged.emit()
        self.errorToast.emit("Mémoire — Erreur", msg)
        return ""

    @Slot(str, result=bool)
    def deleteMemoryEntry(self, path: str) -> bool:
        ok, msg = delete_memory_entry(path, cwd=self._current_cwd)
        self._memory_status = msg
        if ok:
            self.refreshMemory()
            return True
        self.memoryChanged.emit()
        self.errorToast.emit("Mémoire — Erreur", msg)
        return False

    @Slot(int)
    def openPromoteMemory(self, row: int) -> None:
        text = self._messages_model.raw_text(row).strip()
        if not text:
            return
        # Derive a clean default title from the first heading/line, falling back to session title
        first = ""
        for ln in text.splitlines():
            s = ln.strip().lstrip("#").strip()
            if s:
                first = s[:64]
                break
        suggested = first or self._current_session_title or "Note mémoire"
        self.requestPromoteMemory.emit(suggested, text)

    @Slot(str, str, str, str, str, result=str)
    def promoteToMemory(
        self,
        title: str,
        body: str,
        target: str = "knowledge",
        trigger: str = "model_decision",
        description: str = "",
    ) -> str:
        ok, path, msg = promote_to_memory(
            title,
            body,
            target=target,
            cwd=self._current_cwd,
            trigger=trigger,
            description=description,
        )
        self._memory_status = msg
        if ok:
            self.refreshMemory()
            self._toastSignal.emit("Promu en mémoire", msg)
            return path
        self.memoryChanged.emit()
        self.errorToast.emit("Mémoire — Erreur", msg)
        return ""

    # ── Gemini Web (PWA Chat) & Context Transfer ──────────────────────────

    def _write_clipboard_safe(self, text: str) -> bool:
        if copy_to_clipboard(text):
            return True
        try:
            from PySide6.QtGui import QGuiApplication

            cb = QGuiApplication.clipboard()
            if cb is not None:
                cb.setText(text)
                return True
        except Exception:
            pass
        return False

    def _read_clipboard_text_safe(self) -> str:
        clip = read_clipboard()
        if clip.get("kind") == "text" and clip.get("text"):
            return str(clip["text"])
        try:
            from PySide6.QtGui import QGuiApplication

            cb = QGuiApplication.clipboard()
            if cb is not None:
                return str(cb.text() or "")
        except Exception:
            pass
        return ""

    @Slot()
    def openGeminiWeb(self) -> None:
        # Hide HUD because it stays on top of other windows under Wayland/KWin.
        self.requestHideHud.emit()
        ok, info = open_gemini_web()
        if not ok:
            self.errorToast.emit("Gemini Web", info)

    @Slot()
    def prepareTaskToWebBrief(self) -> None:
        brief = build_task_to_web_brief(self._current_session_title, self._messages_model.snapshot())
        if not self._main_window_active:
            self.requestHideHud.emit()
            self.requestShowMain.emit()
        self.requestWebTransferDialog.emit(brief)

    @Slot(str)
    def copyBriefOnly(self, brief_text: str) -> None:
        if not brief_text.strip():
            return
        if self._write_clipboard_safe(brief_text):
            self._toastSignal.emit("Contexte copié", "Collez-le dans Gemini Web (Ctrl+V).")
        else:
            self.errorToast.emit("Presse-papiers", "Impossible de copier le texte.")

    @Slot(str)
    def copyBriefAndOpenWeb(self, brief_text: str) -> None:
        if brief_text.strip():
            self._write_clipboard_safe(brief_text)
        self.requestHideHud.emit()
        ok, info = open_gemini_web()
        if ok:
            self._toastSignal.emit("Gemini Web ouvert", "Contexte copié — collez-le (Ctrl+V) dans votre fil ou Gem.")
        else:
            self.errorToast.emit("Gemini Web", info)

    @Slot(str, bool)
    def importWebClipboardToDraft(self, target_mode: str = "current", is_hud: bool = False) -> None:
        raw = self._read_clipboard_text_safe()
        if not raw.strip():
            self.errorToast.emit("Presse-papiers vide", "Copiez d'abord un extrait depuis Gemini Web.")
            return
        wrapped = wrap_web_to_task_context(raw)
        if target_mode == "new":
            self.newConversation()
        if is_hud:
            self._hud_expanded = True
            self.hudStateChanged.emit()
            self.requestShowHud.emit()
        self.requestInsertDraft.emit(wrapped, is_hud)

    # ── AppImage self-update watcher ──────────────────────────────────────

    def _check_appimage_update(self) -> None:
        if self._app_update_ready or self._initial_appimage_fp is None:
            return
        fp = appimage_fingerprint()
        if fp is not None and fp != self._initial_appimage_fp:
            self._app_update_ready = True
            self._appimage_timer.stop()
            self.appUpdateChanged.emit()
            if self._settings.notifications:
                notify(
                    self._i18n.tr("notify.updated"),
                    self._i18n.tr("notify.updated_appimage"),
                    on_click=lambda: self._open_from_notification(),
                )

    @Slot()
    def restartForUpdate(self) -> None:
        if spawn_replacement_process():
            self.requestRestart.emit()
        else:
            self.errorToast.emit("Redémarrage impossible", "Relancez Goomini manuellement.")

    @Slot()
    def dismissAppUpdate(self) -> None:
        self._app_update_dismissed = True
        self.appUpdateChanged.emit()

    @Slot()
    @Slot(bool)
    def checkForUpdates(self, manual: bool = True) -> None:
        if self._app_update_checking or self._app_update_downloading:
            return
        self._app_update_checking = True
        if manual:
            self._app_update_status = "Vérification des mises à jour…"
        self.appUpdateChanged.emit()

        app_path = current_appimage_path()
        channel = detect_channel(
            self._settings.update_channel,
            __version__,
            app_path.name if app_path else "",
        )

        def worker() -> None:
            rel, err = fetch_latest_release(channel=channel)
            if rel is None:
                self._updateCheckDoneSignal.emit(None, manual, err)
                return
            curr_digest = file_sha256(app_path) if (app_path is not None and rel.asset_digest) else ""
            available = is_release_update_available(rel, __version__, current_digest=curr_digest)
            self._updateCheckDoneSignal.emit(rel if available else False, manual, rel.version)

        threading.Thread(target=worker, daemon=True, name="goomini-check-upd").start()

    @Slot(object, bool, str)
    def _handle_update_check_done(self, result: object, manual: bool, info: str) -> None:
        self._app_update_checking = False
        if result is None:
            if manual:
                self._app_update_status = f"Erreur de vérification : {info}"
                self.errorToast.emit("Mises à jour", self._app_update_status)
            self.appUpdateChanged.emit()
            return
        if result is False:
            self._app_update_available = False
            self._pending_release = None
            if manual:
                self._app_update_status = f"À jour (v{__version__} · dernier : {info})"
            self.appUpdateChanged.emit()
            return

        rel = result
        assert isinstance(rel, ReleaseInfo)
        self._pending_release = rel
        self._app_update_available = True
        self._app_update_dismissed = False
        self._app_update_version = rel.version
        self._app_update_html_url = rel.html_url
        self._app_update_status = f"Nouvelle version disponible : {rel.version} ({rel.channel})"
        self.appUpdateChanged.emit()
        if self._settings.notifications:
            notify(
                self._i18n.tr("notify.update_available"),
                self._i18n.tr("notify.update_ready_msg", version=rel.version, channel=rel.channel),
                on_click=lambda: self._open_from_notification(),
            )

    @Slot()
    def downloadAndInstallUpdate(self) -> None:
        if self._app_update_downloading or self._pending_release is None:
            return
        rel = self._pending_release
        self._app_update_downloading = True
        self._app_update_progress = 0
        self._app_update_status = f"Téléchargement de {rel.version}…"
        self.appUpdateChanged.emit()

        def worker() -> None:
            ok, msg = download_and_replace_appimage(
                rel,
                on_progress=lambda pct: self._updateProgressSignal.emit(pct),
            )
            self._updateInstallDoneSignal.emit(ok, msg)

        threading.Thread(target=worker, daemon=True, name="goomini-dl-upd").start()

    @Slot(int)
    def _handle_update_progress(self, pct: int) -> None:
        if pct != self._app_update_progress:
            self._app_update_progress = pct
            self._app_update_status = f"Téléchargement de {self._app_update_version}… {pct}%"
            self.appUpdateChanged.emit()

    @Slot(bool, str)
    def _handle_update_install_done(self, ok: bool, msg: str) -> None:
        self._app_update_downloading = False
        self._app_update_status = msg
        if ok:
            self._app_update_available = False
            self._app_update_ready = True
            self._appimage_timer.stop()
            self.errorToast.emit("Mise à jour installée", "Cliquez sur Redémarrer pour appliquer la nouvelle version.")
            if self._settings.notifications:
                notify(self._i18n.tr("notify.updated"), msg, on_click=lambda: self._open_from_notification())
        else:
            self.errorToast.emit("Mise à jour échouée", msg)
        self.appUpdateChanged.emit()

    # ── Usage & Models ────────────────────────────────────────────────────

    @Slot()
    def refreshUsage(self) -> None:
        agy_bin = self._settings.agy_binary

        def worker() -> None:
            report = fetch_usage(agy_bin)
            self._usageUpdatedSignal.emit(report)

        threading.Thread(target=worker, daemon=True, name="goomini-usage").start()

    @Slot(object)
    def _handle_usage_updated(self, report: UsageReport) -> None:
        self._usage = report
        self._usage_dict = report.to_dict()
        self.usageChanged.emit()

    @Slot(object)
    def _handle_models_updated(self, models: list[dict[str, str]]) -> None:
        if not self._model_options and models:
            self._model_options = [{"value": m["id"], "name": m["name"]} for m in models]
            self.configChanged.emit()

    # ── Settings ──────────────────────────────────────────────────────────

    @Slot("QVariantMap")
    def updateSettings(self, patch: dict[str, Any]) -> None:
        data = self._settings.to_dict()
        data.update(patch)
        old_sandbox = self._settings.sandbox
        old_theme_mode = self._settings.theme_mode
        old_lang = self._settings.language
        self._settings = Settings.from_dict(data)
        save_settings(self._settings)
        self._usage_timer.setInterval(max(30, self._settings.usage_refresh_seconds) * 1000)
        if self._settings.check_updates_enabled:
            if not self._remote_update_timer.isActive():
                self._remote_update_timer.start()
        else:
            self._remote_update_timer.stop()
        if self._settings.language != old_lang:
            if self._i18n.set_language(self._settings.language):
                self.languageChanged.emit()
        if self._settings.theme_mode != old_theme_mode:
            self.reloadTheme()
        self._refresh_dictation_status_cache()
        self.dictationStateChanged.emit()
        self.settingsChanged.emit()
        if self._settings.sandbox != old_sandbox:
            self.reconnect()

    @Slot(str)
    def setThemeMode(self, mode: str) -> None:
        norm = str(mode or "auto").strip().lower()
        if norm not in ("auto", "light", "dark"):
            norm = "auto"
        if norm == self._settings.theme_mode:
            return
        self._settings.theme_mode = norm
        save_settings(self._settings)
        self.reloadTheme()
        self.settingsChanged.emit()

    @Slot()
    def cycleThemeMode(self) -> None:
        order = ("auto", "light", "dark")
        curr = self._settings.theme_mode if self._settings.theme_mode in order else "auto"
        nxt = order[(order.index(curr) + 1) % len(order)]
        self.setThemeMode(nxt)

    @Slot(int)
    def setUiZoom(self, zoom: int) -> None:
        clamped = max(75, min(150, int(zoom)))
        if clamped == self._settings.ui_zoom:
            return
        self._settings.ui_zoom = clamped
        save_settings(self._settings)
        self.settingsChanged.emit()

    @Slot(int)
    def adjustUiZoom(self, delta: int) -> None:
        self.setUiZoom(self._settings.ui_zoom + int(delta))

    @Slot(int, int, int, int, bool)
    def saveWindowState(self, x: int, y: int, width: int, height: int, maximized: bool) -> None:
        changed = False
        is_max = bool(maximized)
        if self._settings.window_maximized != is_max:
            self._settings.window_maximized = is_max
            changed = True
        if not is_max:
            w = max(820, int(width))
            h = max(540, int(height))
            if self._settings.window_width != w:
                self._settings.window_width = w
                changed = True
            if self._settings.window_height != h:
                self._settings.window_height = h
                changed = True
            if self._settings.window_x != int(x):
                self._settings.window_x = int(x)
                changed = True
            if self._settings.window_y != int(y):
                self._settings.window_y = int(y)
                changed = True
        if changed:
            save_settings(self._settings)
            self.settingsChanged.emit()

    @Slot(int, int)
    def saveHudState(self, width: int, height: int) -> None:
        w = max(520, int(width))
        h = max(320, int(height))
        if self._settings.hud_expanded_width != w or self._settings.hud_expanded_height != h:
            self._settings.hud_expanded_width = w
            self._settings.hud_expanded_height = h
            save_settings(self._settings)
            self.settingsChanged.emit()

    @Slot()
    def reloadTheme(self) -> None:
        self._palette = load_kde_palette(theme_mode=self._settings.theme_mode)
        self._messages_model.rerender_all()
        if self._hud_response_raw:
            self._hud_response_html = self._render_markdown(self._hud_response_raw)
            self.hudStateChanged.emit()
        self.themeChanged.emit()

    # ── External D-Bus / KRunner / Dolphin entrypoints ────────────────────

    def handle_external_ask(self, prompt: str, *, hud: bool = False) -> None:
        if hud:
            self.requestShowHud.emit()
            self.sendHudPrompt(prompt)
        else:
            self.requestShowMain.emit()
            self.sendPrompt(prompt)

    def handle_external_attach(self, paths: list[str], *, auto_ask: bool = False) -> None:
        for p in paths:
            self._add_attachment_path(p, target="main")
        self.requestShowMain.emit()
        if auto_ask and paths:
            names = ", ".join(Path(p).name for p in paths[:5])
            self.sendPrompt(f"Analyse et résume : {names}")

    def handle_krunner_run(self, match_id: str, _action_id: str) -> None:
        if match_id == "action:show":
            self.requestShowMain.emit()
        elif match_id == "action:hud":
            self.requestShowHud.emit()
        elif match_id == "action:hud-new":
            self.openHudNewConversation()
        elif match_id == "action:shot":
            self.captureScreenshot("region", "hud")
        elif match_id == "action:clip":
            self.attachClipboard("hud")
            self.requestShowHud.emit()
        elif match_id.startswith("ask:"):
            self.handle_external_ask(match_id[4:], hud=False)
        elif match_id.startswith("hud:"):
            self.handle_external_ask(match_id[4:], hud=True)
        elif match_id.startswith("conv:"):
            self.requestShowMain.emit()
            self.openConversation(match_id[5:])

    # ── Quick Write / Voice dictation (Gemini default, Whisper opt-in) ────

    def _refresh_dictation_status_cache(self) -> None:
        whisper_info = detect_whisper_backend(self._settings.whisper_command)
        inj_info = detect_injection_backend()
        model_options = [
            {"id": m, "label": f"{m} ({WHISPER_MODEL_SIZES.get(m, '')})", "downloaded": m in whisper_info["models"]}
            for m in WHISPER_MODELS
        ]
        self._dictation_status_map = {
            "whisper": whisper_info,
            "injection": inj_info,
            "models": model_options,
        }

    @Property(str, notify=dictationStateChanged)
    def dictationState(self) -> str:
        return self._dictation_state

    @Property(str, notify=dictationStateChanged)
    def dictationMode(self) -> str:
        return self._dictation_mode

    @Property(int, notify=dictationStateChanged)
    def dictationSeconds(self) -> int:
        return self._dictation_seconds

    @Property(str, notify=dictationStateChanged)
    def dictationMessage(self) -> str:
        return self._dictation_message

    @Property(bool, notify=dictationStateChanged)
    def dictationHasSelection(self) -> bool:
        return bool(self._dictation_selection.strip())

    @Property(str, notify=dictationStateChanged)
    def dictationBackendLabel(self) -> str:
        return "Whisper" if self._settings.dictation_backend == "whisper" else "Gemini"

    @Property("QVariantMap", notify=dictationStateChanged)
    def dictationStatusMap(self) -> dict[str, Any]:
        return self._dictation_status_map

    @Property(bool, notify=dictationStateChanged)
    def whisperDownloading(self) -> bool:
        return self._whisper_downloading

    @Property(int, notify=dictationStateChanged)
    def whisperDownloadProgress(self) -> int:
        return self._whisper_download_progress

    @Property(str, notify=dictationStateChanged)
    def whisperDownloadStatus(self) -> str:
        return self._whisper_download_status

    @Slot()
    def refreshDictationStatus(self) -> None:
        self._refresh_dictation_status_cache()
        self.dictationStateChanged.emit()

    @Slot(str)
    def downloadWhisperModel(self, model_name: str = "base") -> None:
        if self._whisper_downloading:
            return
        self._whisper_downloading = True
        self._whisper_download_progress = 0
        self._whisper_download_status = self._i18n.tr("dictation.whisper_downloading", model=model_name)
        self.dictationStateChanged.emit()

        def worker() -> None:
            ok, msg = download_whisper_model(
                model_name,
                on_progress=lambda pct, info: self._whisperDlProgressSignal.emit(pct, info),
            )
            self._whisperDlDoneSignal.emit(ok, msg)

        threading.Thread(target=worker, daemon=True, name="goomini-whisper-dl").start()

    @Slot(int, str)
    def _handle_whisper_dl_progress(self, pct: int, info: str) -> None:
        self._whisper_download_progress = pct
        self._whisper_download_status = f"{pct}% · {info}" if info else f"{pct}%"
        self.dictationStateChanged.emit()

    @Slot(bool, str)
    def _handle_whisper_dl_done(self, ok: bool, msg: str) -> None:
        self._whisper_downloading = False
        if ok:
            self._whisper_download_progress = 100
            self._whisper_download_status = self._i18n.tr("dictation.whisper_downloaded")
        else:
            self._whisper_download_progress = 0
            self._whisper_download_status = msg
        self._refresh_dictation_status_cache()
        self.dictationStateChanged.emit()

    def _on_dictation_tick(self) -> None:
        self._dictation_seconds += 1
        self.dictationStateChanged.emit()

    def _hide_dictation_pill(self) -> None:
        if self._dictation_state in ("done", "error", "idle"):
            self._dictation_state = "idle"
            self._dictation_message = ""
            self.dictationStateChanged.emit()
            self.requestHideDictationPill.emit()

    @Slot(str)
    def toggleDictation(self, mode: str = "dictate") -> None:
        """Toggle Quick Write dictation.

        mode: 'dictate' (global insert at cursor), 'edit' (rewrite selection),
              'in_app' (insert into main prompt input), 'in_app_hud' (insert into HUD prompt input).
        """
        norm_mode = mode if mode in ("dictate", "edit", "in_app", "in_app_hud") else "dictate"
        if self._dictation_state == "processing":
            return
        if self._dictation_state == "recording":
            self._stop_and_transcribe_dictation()
            return

        # Stop any raw audio-attachment recording to avoid microphone conflicts
        if self._recording:
            self.cancelVoiceRecording()

        self._dictation_hide_timer.stop()
        selection = ""
        if norm_mode == "edit":
            selection = read_selected_text()
            if not selection.strip():
                self._dictation_mode = norm_mode
                self._dictation_state = "error"
                self._dictation_message = self._i18n.tr("dictation.no_selection")
                self.dictationStateChanged.emit()
                self.requestShowDictationPill.emit()
                self._dictation_hide_timer.start(2600)
                return

        self._dictation_mode = norm_mode
        self._dictation_selection = selection
        self._dictation_recorder.sample_rate = self._settings.audio_sample_rate
        ok, err = self._dictation_recorder.start()
        if not ok:
            self._dictation_state = "error"
            self._dictation_message = err or self._i18n.tr("dictation.mic_unavailable")
            self.dictationStateChanged.emit()
            self.requestShowDictationPill.emit()
            self._dictation_hide_timer.start(3000)
            return

        self._dictation_state = "recording"
        self._dictation_seconds = 0
        self._dictation_message = (
            self._i18n.tr("dictation.editing_selection") if norm_mode == "edit"
            else self._i18n.tr("dictation.listening")
        )
        self._dictation_timer.start()
        self.dictationStateChanged.emit()
        self.requestShowDictationPill.emit()

    @Slot()
    def cancelDictation(self) -> None:
        self._dictation_timer.stop()
        self._dictation_hide_timer.stop()
        if self._dictation_state == "recording":
            self._dictation_recorder.cancel()
        self._dictation_state = "idle"
        self._dictation_seconds = 0
        self._dictation_message = ""
        self._dictation_selection = ""
        self.dictationStateChanged.emit()
        self.requestHideDictationPill.emit()

    def _run_ephemeral_acp_prompt(self, blocks: list[dict[str, Any]], timeout: float = 90.0) -> tuple[bool, str, str]:
        if not self._connected or not self._acp.initialized:
            return False, "", self._i18n.tr("dictation.not_connected")
        sid = ""
        cwd = str(Path.home())
        try:
            res = self._acp.session_new(cwd, timeout=25.0)
            sid = str(res.get("sessionId") or "")
            if not sid:
                return False, "", self._i18n.tr("dictation.session_failed")
            self._deleted_session_ids.add(sid)
            with self._dictation_lock:
                self._dictation_buffers[sid] = []
            # Best effort: keep ephemeral dictation fast
            try:
                self._acp.session_set_config_option(sid, "thought_level", "low", timeout=5.0)
            except AcpError:
                pass
            self._acp.session_prompt(sid, blocks, timeout=timeout)
            with self._dictation_lock:
                chunks = self._dictation_buffers.pop(sid, [])
            text = clean_transcript_output("".join(chunks))
            if not text:
                return False, "", self._i18n.tr("dictation.empty_result")
            return True, text, ""
        except AcpError as exc:
            return False, "", str(exc)
        finally:
            if sid:
                with self._dictation_lock:
                    self._dictation_buffers.pop(sid, None)
                try:
                    self._acp.session_close(sid, timeout=5.0)
                except AcpError:
                    pass
                # Clean the ephemeral session from disk so it never clutters history
                threading.Thread(
                    target=delete_conversation,
                    args=(sid, self._settings.agy_binary),
                    daemon=True,
                    name="goomini-dict-clean",
                ).start()

    def _stop_and_transcribe_dictation(self) -> None:
        self._dictation_timer.stop()
        wav_path = self._dictation_recorder.stop()
        mode = self._dictation_mode
        selection = self._dictation_selection
        self._dictation_seconds = 0
        if not wav_path:
            self._dictation_state = "error"
            self._dictation_message = self._i18n.tr("dictation.empty_audio")
            self.dictationStateChanged.emit()
            self._dictation_hide_timer.start(2200)
            return

        self._dictation_state = "processing"
        self._dictation_message = self._i18n.tr("dictation.transcribing", backend=self.dictationBackendLabel)
        self.dictationStateChanged.emit()

        backend = self._settings.dictation_backend
        cleanup = bool(self._settings.dictation_cleanup)
        lang = self._settings.dictation_language
        whisper_cmd = self._settings.whisper_command
        whisper_mdl = self._settings.whisper_model

        def worker() -> None:
            try:
                if backend == "whisper":
                    ok, raw_text, err = transcribe_with_whisper(
                        wav_path,
                        custom_command=whisper_cmd,
                        model=whisper_mdl,
                        language=lang,
                    )
                    if not ok:
                        self._dictationDoneSignal.emit(False, "", mode, err)
                        return
                    if not raw_text.strip():
                        self._dictationDoneSignal.emit(False, "", mode, self._i18n.tr("dictation.empty_result"))
                        return
                    # Optional Gemini cleanup or voice-edit rewrite on top of Whisper transcript
                    if mode == "edit" and selection and self._connected and self._acp.initialized:
                        edit_prompt = (
                            f"Applique cette instruction à la sélection ci-dessous.\n"
                            f"Instruction : {raw_text}\n"
                            "Renvoie EXCLUSIVEMENT le texte final réécrit, sans préambule ni guillemets ni bloc ```.\n\n"
                            f"Sélection :\n{selection}"
                        )
                        ok2, rewritten, _err2 = self._run_ephemeral_acp_prompt([{"type": "text", "text": edit_prompt}])
                        if ok2 and rewritten:
                            self._dictationDoneSignal.emit(True, rewritten, mode, "")
                            return
                    if cleanup and self._connected and self._acp.initialized:
                        ok2, polished, _err2 = self._run_ephemeral_acp_prompt(
                            [{"type": "text", "text": build_cleanup_prompt(raw_text, language=lang)}]
                        )
                        if ok2 and polished:
                            self._dictationDoneSignal.emit(True, polished, mode, "")
                            return
                    self._dictationDoneSignal.emit(True, raw_text.strip(), mode, "")
                else:
                    prompt_text = build_dictation_prompt(
                        cleanup=cleanup,
                        language=lang,
                        edit_selection=selection if mode == "edit" else "",
                    )
                    audio_block = encode_file_to_acp_block(wav_path)
                    ok, text, err = self._run_ephemeral_acp_prompt(
                        [{"type": "text", "text": prompt_text}, audio_block]
                    )
                    self._dictationDoneSignal.emit(ok, text, mode, err)
            finally:
                try:
                    Path(wav_path).unlink(missing_ok=True)
                except OSError:
                    pass

        threading.Thread(target=worker, daemon=True, name="goomini-dictation").start()

    @Slot(bool, str, str, str)
    def _handle_dictation_done(self, ok: bool, text: str, mode: str, error: str) -> None:
        self._dictation_selection = ""
        if not ok:
            self._dictation_state = "error"
            self._dictation_message = error or self._i18n.tr("common.error")
            self.dictationStateChanged.emit()
            self._dictation_hide_timer.start(3200)
            return

        if mode in ("in_app", "in_app_hud"):
            self.requestInsertDraft.emit(text, mode == "in_app_hud")
            self._dictation_state = "done"
            self._dictation_message = self._i18n.tr("dictation.inserted")
            self.dictationStateChanged.emit()
            self._dictation_hide_timer.start(1000)
            return

        # Global Quick Write (dictate / edit)
        res = copy_and_paste_text(text, auto_paste=bool(self._settings.dictation_auto_paste))
        if not res["copied"]:
            # Fallback to Qt clipboard
            try:
                from PySide6.QtWidgets import QApplication

                cb = QApplication.clipboard()
                if cb is not None:
                    cb.setText(text)
                    res["copied"] = True
            except Exception:
                pass

        if res["pasted"]:
            self._dictation_state = "done"
            self._dictation_message = self._i18n.tr("dictation.pasted")
            self._dictation_hide_timer.start(1100)
        elif res["copied"]:
            self._dictation_state = "done"
            self._dictation_message = self._i18n.tr("dictation.copied_hint")
            if self._settings.notifications:
                notify(
                    self._i18n.tr("dictation.notif_title"),
                    self._i18n.tr("dictation.notif_copied"),
                    timeout_ms=3500,
                )
            self._dictation_hide_timer.start(1900)
        else:
            self._dictation_state = "error"
            self._dictation_message = self._i18n.tr("dictation.clipboard_failed")
            self._dictation_hide_timer.start(3000)
        self.dictationStateChanged.emit()
