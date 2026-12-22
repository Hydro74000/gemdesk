"""Qt list models exposed to QML for conversations, messages, and attachments."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt


class ConversationsModel(QAbstractListModel):
    IdRole = Qt.ItemDataRole.UserRole + 1
    TitleRole = Qt.ItemDataRole.UserRole + 2
    CwdRole = Qt.ItemDataRole.UserRole + 3
    UpdatedAtRole = Qt.ItemDataRole.UserRole + 4
    ActiveRole = Qt.ItemDataRole.UserRole + 5
    BusyRole = Qt.ItemDataRole.UserRole + 6
    QueuedCountRole = Qt.ItemDataRole.UserRole + 7

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._all: list[dict[str, Any]] = []
        self._filtered: list[dict[str, Any]] = []
        self._query: str = ""
        self._active_id: str = ""
        self._busy_ids: set[str] = set()
        self._queued_counts: dict[str, int] = {}

    def roleNames(self) -> dict[int, QByteArray]:
        return {
            self.IdRole: QByteArray(b"sessionId"),
            self.TitleRole: QByteArray(b"title"),
            self.CwdRole: QByteArray(b"cwd"),
            self.UpdatedAtRole: QByteArray(b"updatedAt"),
            self.ActiveRole: QByteArray(b"isActive"),
            self.BusyRole: QByteArray(b"isBusy"),
            self.QueuedCountRole: QByteArray(b"queuedCount"),
        }

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._filtered)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid() or not (0 <= index.row() < len(self._filtered)):
            return None
        item = self._filtered[index.row()]
        if role == self.IdRole:
            return item.get("id", "")
        if role == self.TitleRole:
            return item.get("title", "") or item.get("id", "")[:8]
        if role == self.CwdRole:
            return item.get("cwd", "")
        if role == self.UpdatedAtRole:
            return item.get("updatedAt", "")
        if role == self.ActiveRole:
            return item.get("id", "") == self._active_id
        if role == self.BusyRole:
            return item.get("id", "") in self._busy_ids
        if role == self.QueuedCountRole:
            return self._queued_counts.get(item.get("id", ""), 0)
        return None

    def raw_items(self) -> list[dict[str, Any]]:
        return list(self._all)

    def set_items(self, items: list[dict[str, Any]]) -> None:
        # Sort strictly by ISO-8601 updatedAt descending because `agy acp` session/list
        # does not guarantee global chronological ordering across workspaces.
        self._all = sorted(
            items,
            key=lambda x: str(x.get("updatedAt") or ""),
            reverse=True,
        )
        self._apply_filter()

    def set_filter(self, query: str) -> None:
        self._query = query.strip().lower()
        self._apply_filter()

    def set_active(self, session_id: str) -> None:
        if self._active_id == session_id:
            return
        self._active_id = session_id
        if self._filtered:
            top = self.index(0, 0)
            bottom = self.index(len(self._filtered) - 1, 0)
            self.dataChanged.emit(top, bottom, [self.ActiveRole])

    def set_runtime_badges(self, busy_ids: set[str], queued_counts: dict[str, int]) -> None:
        new_busy = set(busy_ids)
        new_queued = {k: v for k, v in queued_counts.items() if v > 0}
        if new_busy == self._busy_ids and new_queued == self._queued_counts:
            return
        self._busy_ids = new_busy
        self._queued_counts = new_queued
        if self._filtered:
            top = self.index(0, 0)
            bottom = self.index(len(self._filtered) - 1, 0)
            self.dataChanged.emit(top, bottom, [self.BusyRole, self.QueuedCountRole])

    def rename_item(self, session_id: str, new_title: str) -> bool:
        updated = False
        for item in self._all:
            if item.get("id") == session_id:
                item["title"] = new_title
                updated = True
                break
        if updated:
            self._apply_filter()
        return updated

    def remove_item(self, session_id: str) -> bool:
        before = len(self._all)
        self._all = [item for item in self._all if item.get("id") != session_id]
        if len(self._all) != before:
            self._apply_filter()
            return True
        return False

    def _apply_filter(self) -> None:
        self.beginResetModel()
        if not self._query:
            self._filtered = list(self._all)
        else:
            self._filtered = [
                item
                for item in self._all
                if self._query in str(item.get("title", "")).lower()
                or self._query in str(item.get("cwd", "")).lower()
            ]
        self.endResetModel()


def _compact_title(raw: str) -> tuple[str, str]:
    """Return (single_line_title, full_multiline_if_trimmed)."""
    cleaned = raw.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not cleaned:
        return "Outil", ""
    lines = [ln.strip() for ln in cleaned.split("\n") if ln.strip()]
    first = lines[0] if lines else cleaned
    if len(lines) > 1 or len(first) > 120:
        short = (first[:117] + "…") if len(first) > 120 else first
        return short, cleaned[:1200]
    return first, ""


def update_tool_call_entry(existing: dict[str, Any] | None, tc_update: dict[str, Any]) -> dict[str, Any]:
    """Create or update a normalized tool-call dictionary with safe size caps."""
    raw_title = str(tc_update.get("title") or "")
    short_title, extra_detail = _compact_title(raw_title) if raw_title else ("", "")

    if existing is None:
        target: dict[str, Any] = {
            "id": str(tc_update.get("toolCallId", "")),
            "title": short_title or "Outil",
            "kind": str(tc_update.get("kind") or "other"),
            "status": str(tc_update.get("status") or "pending"),
            "detail": extra_detail,
            "diff": "",
        }
    else:
        target = existing
        if short_title:
            target["title"] = short_title
        if extra_detail and not target["detail"]:
            target["detail"] = extra_detail
        if tc_update.get("kind"):
            target["kind"] = str(tc_update["kind"])
        if tc_update.get("status"):
            target["status"] = str(tc_update["status"])

    raw_content = tc_update.get("content") or []
    if isinstance(raw_content, list) and raw_content:
        texts: list[str] = []
        diffs: list[str] = []
        for block in raw_content:
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype == "diff":
                path = block.get("path", "")
                old_t = block.get("oldText") or ""
                new_t = block.get("newText") or ""
                diffs.append(f"--- {path}\n+++ {path}\n- {old_t[:350]}\n+ {new_t[:350]}")
            elif btype == "content" and isinstance(block.get("content"), dict):
                t = block["content"].get("text")
                if t:
                    texts.append(str(t))
            elif block.get("text"):
                texts.append(str(block["text"]))
        if texts:
            target["detail"] = "\n".join(texts)[:1200]
        if diffs:
            target["diff"] = "\n\n".join(diffs)[:1600]
    elif tc_update.get("rawInput"):
        target["detail"] = str(tc_update["rawInput"])[:1000]

    locations = tc_update.get("locations") or []
    if locations and not target["detail"]:
        paths = [str(loc.get("path", "")) for loc in locations if isinstance(loc, dict)]
        target["detail"] = ", ".join(p for p in paths if p)[:500]
    return target


def extract_plan_steps(update: dict[str, Any]) -> list[dict[str, str]] | None:
    """Extract normalized `update_steps` / ACP `plan` checklist entries if present.

    Returns a list of `{'title': str, 'status': str}` or None if this update is not a plan.
    """
    kind = str(update.get("sessionUpdate", ""))
    raw_steps: Any = None
    if kind == "plan":
        raw_steps = update.get("entries") or update.get("steps")
    elif kind in ("tool_call", "tool_call_update"):
        name = str(update.get("name") or "").lower()
        title = str(update.get("title") or "").lower()
        if name == "update_steps" or "update_steps" in title:
            args = update.get("args") or update.get("rawInput") or {}
            if isinstance(args, dict):
                raw_steps = args.get("steps")
    if not isinstance(raw_steps, list):
        return None
    out: list[dict[str, str]] = []
    for item in raw_steps:
        if not isinstance(item, dict):
            continue
        t = str(item.get("title") or item.get("content") or "").strip()
        st = str(item.get("status") or "pending").strip().lower()
        if st == "completed":
            st = "done"
        if t:
            out.append({"title": t, "status": st})
    return out if out else None


def is_update_steps_call(update: dict[str, Any]) -> bool:
    name = str(update.get("name") or "").lower()
    title = str(update.get("title") or "").lower()
    return name == "update_steps" or title == "run update_steps"


def extract_questions(update: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Extract normalized `ask_question` entries if present.

    Returns a list of `{'question': str, 'options': list[str], 'isMultiSelect': bool}`
    or None if this update is not an `ask_question` tool call.
    """
    kind = str(update.get("sessionUpdate", ""))
    if kind not in ("tool_call", "tool_call_update"):
        return None
    name = str(update.get("name") or "").lower()
    title = str(update.get("title") or "").lower()
    if name != "ask_question" and "ask_question" not in title:
        return None
    args = update.get("args") or update.get("rawInput") or {}
    raw_qs = args.get("questions") if isinstance(args, dict) else None
    if not isinstance(raw_qs, list):
        return None
    out: list[dict[str, Any]] = []
    for item in raw_qs:
        if not isinstance(item, dict):
            continue
        q = str(item.get("question") or "").strip()
        raw_opts = item.get("options") or []
        opts = [str(o).strip() for o in raw_opts if str(o).strip()] if isinstance(raw_opts, list) else []
        if q:
            out.append({
                "question": q,
                "options": opts,
                "isMultiSelect": bool(item.get("is_multi_select") or item.get("isMultiSelect")),
            })
    return out if out else None


def is_ask_question_call(update: dict[str, Any]) -> bool:
    name = str(update.get("name") or "").lower()
    title = str(update.get("title") or "").lower()
    return name == "ask_question" or title == "run ask_question"


def format_question_answers(answers: list[dict[str, Any]]) -> str:
    """Format interactive QuestionCard responses into a clear, readable prompt reply."""
    lines: list[str] = []
    for idx, entry in enumerate(answers, start=1):
        if not isinstance(entry, dict):
            continue
        q = str(entry.get("question") or f"Question {idx}").strip()
        selected = [str(s).strip() for s in (entry.get("selected") or []) if str(s).strip()]
        other = str(entry.get("other") or "").strip()
        chosen = list(selected)
        if other:
            chosen.append(f"Autre : {other}")
        if not chosen:
            continue
        lines.append(f"{idx}. {q}\n   → {' ; '.join(chosen)}")
    if not lines:
        return ""
    return "Réponses aux questions :\n" + "\n".join(lines)


class MessagesModel(QAbstractListModel):
    RoleRole = Qt.ItemDataRole.UserRole + 1
    RawTextRole = Qt.ItemDataRole.UserRole + 2
    HtmlRole = Qt.ItemDataRole.UserRole + 3
    ThoughtRole = Qt.ItemDataRole.UserRole + 4
    ThoughtExpandedRole = Qt.ItemDataRole.UserRole + 5
    ToolCallsRole = Qt.ItemDataRole.UserRole + 6
    AttachmentsRole = Qt.ItemDataRole.UserRole + 7
    TimestampRole = Qt.ItemDataRole.UserRole + 8
    StreamingRole = Qt.ItemDataRole.UserRole + 9
    PlanStepsRole = Qt.ItemDataRole.UserRole + 10
    QuestionsRole = Qt.ItemDataRole.UserRole + 11
    QuestionsAnsweredRole = Qt.ItemDataRole.UserRole + 12

    def __init__(self, renderer, parent=None) -> None:
        super().__init__(parent)
        self._renderer = renderer
        self._items: list[dict[str, Any]] = []

    def roleNames(self) -> dict[int, QByteArray]:
        return {
            self.RoleRole: QByteArray(b"role"),
            self.RawTextRole: QByteArray(b"rawText"),
            self.HtmlRole: QByteArray(b"htmlText"),
            self.ThoughtRole: QByteArray(b"thought"),
            self.ThoughtExpandedRole: QByteArray(b"thoughtExpanded"),
            self.ToolCallsRole: QByteArray(b"toolCalls"),
            self.AttachmentsRole: QByteArray(b"attachments"),
            self.TimestampRole: QByteArray(b"timestamp"),
            self.StreamingRole: QByteArray(b"streaming"),
            self.PlanStepsRole: QByteArray(b"planSteps"),
            self.QuestionsRole: QByteArray(b"questions"),
            self.QuestionsAnsweredRole: QByteArray(b"questionsAnswered"),
        }

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._items)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid() or not (0 <= index.row() < len(self._items)):
            return None
        item = self._items[index.row()]
        mapping = {
            self.RoleRole: "role",
            self.RawTextRole: "rawText",
            self.HtmlRole: "htmlText",
            self.ThoughtRole: "thought",
            self.ThoughtExpandedRole: "thoughtExpanded",
            self.ToolCallsRole: "toolCalls",
            self.AttachmentsRole: "attachments",
            self.TimestampRole: "timestamp",
            self.StreamingRole: "streaming",
            self.PlanStepsRole: "planSteps",
            self.QuestionsRole: "questions",
            self.QuestionsAnsweredRole: "questionsAnswered",
        }
        key = mapping.get(role)
        if key == "questionsAnswered":
            return bool(item.get(key, False))
        return item.get(key) if key else None

    def clear(self) -> None:
        self.beginResetModel()
        self._items.clear()
        self.endResetModel()

    def replace_all(self, items: list[dict[str, Any]]) -> None:
        """Replace all messages in a single model reset (used after batched session/load replay)."""
        self.beginResetModel()
        self._items = list(items)
        self.endResetModel()

    def snapshot(self) -> list[dict[str, Any]]:
        """Return a shallow list copy of current message dicts for background session persistence."""
        return [
            dict(
                item,
                toolCalls=list(item.get("toolCalls") or []),
                planSteps=list(item.get("planSteps") or []),
                questions=list(item.get("questions") or []),
                attachments=list(item.get("attachments") or []),
            )
            for item in self._items
        ]

    def append_message(
        self,
        role: str,
        text: str = "",
        *,
        thought: str = "",
        thought_expanded: bool = False,
        attachments: list[dict[str, str]] | None = None,
        timestamp: str = "",
        streaming: bool = False,
    ) -> int:
        row = len(self._items)
        self.beginInsertRows(QModelIndex(), row, row)
        self._items.append(
            {
                "role": role,
                "rawText": text,
                "htmlText": self._renderer(text) if text else "",
                "thought": thought,
                "thoughtExpanded": thought_expanded,
                "toolCalls": [],
                "planSteps": [],
                "questions": [],
                "questionsAnswered": False,
                "attachments": list(attachments or []),
                "timestamp": timestamp,
                "streaming": streaming,
            }
        )
        self.endInsertRows()
        return row

    def append_text_chunk(self, row: int, chunk: str, *, render: bool = True) -> None:
        if not (0 <= row < len(self._items)):
            return
        item = self._items[row]
        item["rawText"] = item["rawText"] + chunk
        if render:
            item["htmlText"] = self._renderer(item["rawText"])
            idx = self.index(row, 0)
            self.dataChanged.emit(idx, idx, [self.RawTextRole, self.HtmlRole])

    def flush_row_markdown(self, row: int) -> None:
        if not (0 <= row < len(self._items)):
            return
        item = self._items[row]
        item["htmlText"] = self._renderer(item["rawText"]) if item["rawText"] else ""
        idx = self.index(row, 0)
        self.dataChanged.emit(idx, idx, [self.RawTextRole, self.HtmlRole, self.ThoughtRole])

    def rerender_all(self) -> None:
        """Re-render Markdown HTML for all assistant messages (e.g. after theme change)."""
        if not self._items:
            return
        changed = False
        for item in self._items:
            if item.get("role") == "assistant" and item.get("rawText"):
                item["htmlText"] = self._renderer(item["rawText"])
                changed = True
        if changed:
            top = self.index(0, 0)
            bottom = self.index(len(self._items) - 1, 0)
            self.dataChanged.emit(top, bottom, [self.HtmlRole])

    def append_thought_chunk(self, row: int, chunk: str, *, emit_signal: bool = True) -> None:
        if not (0 <= row < len(self._items)):
            return
        item = self._items[row]
        item["thought"] = item["thought"] + chunk
        if emit_signal:
            idx = self.index(row, 0)
            self.dataChanged.emit(idx, idx, [self.ThoughtRole])

    def toggle_thought(self, row: int) -> None:
        if not (0 <= row < len(self._items)):
            return
        self._items[row]["thoughtExpanded"] = not self._items[row]["thoughtExpanded"]
        idx = self.index(row, 0)
        self.dataChanged.emit(idx, idx, [self.ThoughtExpandedRole])

    def upsert_tool_call(self, row: int, tc_update: dict[str, Any]) -> None:
        if not (0 <= row < len(self._items)):
            return
        tc_id = str(tc_update.get("toolCallId", ""))
        calls: list[dict[str, Any]] = self._items[row]["toolCalls"]
        target = next((c for c in calls if c["id"] == tc_id), None)
        updated = update_tool_call_entry(target, tc_update)
        if target is None:
            calls.append(updated)

        idx = self.index(row, 0)
        self.dataChanged.emit(idx, idx, [self.ToolCallsRole])

    def set_plan_steps(self, row: int, steps: list[dict[str, str]]) -> None:
        if not (0 <= row < len(self._items)):
            return
        self._items[row]["planSteps"] = list(steps)
        idx = self.index(row, 0)
        self.dataChanged.emit(idx, idx, [self.PlanStepsRole])

    def set_questions(self, row: int, questions: list[dict[str, Any]]) -> None:
        if not (0 <= row < len(self._items)):
            return
        self._items[row]["questions"] = list(questions)
        self._items[row]["questionsAnswered"] = False
        idx = self.index(row, 0)
        self.dataChanged.emit(idx, idx, [self.QuestionsRole, self.QuestionsAnsweredRole])

    def mark_questions_answered(self, row: int, answered: bool = True) -> None:
        if not (0 <= row < len(self._items)):
            return
        if bool(self._items[row].get("questionsAnswered")) == answered:
            return
        self._items[row]["questionsAnswered"] = answered
        idx = self.index(row, 0)
        self.dataChanged.emit(idx, idx, [self.QuestionsAnsweredRole])

    def mark_all_questions_answered(self) -> None:
        for row, item in enumerate(self._items):
            if item.get("questions") and not item.get("questionsAnswered"):
                item["questionsAnswered"] = True
                idx = self.index(row, 0)
                self.dataChanged.emit(idx, idx, [self.QuestionsAnsweredRole])

    def set_streaming(self, row: int, streaming: bool) -> None:
        if not (0 <= row < len(self._items)):
            return
        self._items[row]["streaming"] = streaming
        idx = self.index(row, 0)
        self.dataChanged.emit(idx, idx, [self.StreamingRole])

    def raw_text(self, row: int) -> str:
        if 0 <= row < len(self._items):
            return str(self._items[row]["rawText"])
        return ""

    def count(self) -> int:
        return len(self._items)
