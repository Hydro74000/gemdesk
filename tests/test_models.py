"""Unit tests for Qt list models."""

from __future__ import annotations

import unittest

from goomini.models import (
    ConversationsModel,
    extract_plan_steps,
    extract_questions,
    format_question_answers,
    is_ask_question_call,
    is_update_steps_call,
    update_tool_call_entry,
)


class TestConversationsModel(unittest.TestCase):
    def test_sorts_strictly_by_updated_at_descending(self) -> None:
        model = ConversationsModel()
        model.set_items(
            [
                {"id": "old", "title": "Old", "cwd": "/a", "updatedAt": "2026-12-01T10:00:00Z"},
                {"id": "newest", "title": "Newest", "cwd": "/b", "updatedAt": "2026-12-19T19:31:20Z"},
                {"id": "mid", "title": "Mid", "cwd": "/a", "updatedAt": "2026-12-19T17:04:28Z"},
            ]
        )
        items = model.raw_items()
        self.assertEqual([x["id"] for x in items], ["newest", "mid", "old"])

    def test_rename_item(self) -> None:
        model = ConversationsModel()
        model.set_items([{"id": "c1", "title": "Old", "cwd": "/a", "updatedAt": "2026-12-19T10:00:00Z"}])
        self.assertTrue(model.rename_item("c1", "New Title"))
        self.assertEqual(model.raw_items()[0]["title"], "New Title")
        self.assertFalse(model.rename_item("missing", "X"))

    def test_remove_item(self) -> None:
        model = ConversationsModel()
        model.set_items(
            [
                {"id": "c1", "title": "One", "cwd": "/a", "updatedAt": "2026-12-19T10:00:00Z"},
                {"id": "c2", "title": "Two", "cwd": "/a", "updatedAt": "2026-12-19T09:00:00Z"},
            ]
        )
        self.assertTrue(model.remove_item("c1"))
        self.assertEqual([x["id"] for x in model.raw_items()], ["c2"])
        self.assertFalse(model.remove_item("c1"))

    def test_update_tool_call_entry_caps_and_updates(self) -> None:
        entry = update_tool_call_entry(None, {"toolCallId": "tc1", "title": "echo hi\nls -la\npwd", "status": "in_progress"})
        self.assertEqual(entry["title"], "echo hi")
        self.assertIn("ls -la", entry["detail"])
        entry2 = update_tool_call_entry(None, {"toolCallId": "tc2", "title": "x" * 500, "status": "in_progress"})
        self.assertLessEqual(len(entry2["title"]), 120)
        self.assertTrue(entry2["title"].endswith("…"))
        entry = update_tool_call_entry(
            entry,
            {"toolCallId": "tc1", "status": "completed", "content": [{"type": "text", "text": "A" * 5000}]},
        )
        self.assertEqual(entry["status"], "completed")
        self.assertEqual(len(entry["detail"]), 1200)

    def test_replay_builder_splits_turns_cleanly(self) -> None:
        import sys
        from PySide6.QtCore import QCoreApplication
        from goomini.controller import GoominiController

        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        ctrl = GoominiController()
        events = [
            {"sessionUpdate": "user_message_chunk", "content": {"type": "text", "text": "Q1"}},
            {"sessionUpdate": "tool_call", "toolCallId": "t1", "title": "ls", "status": "in_progress"},
            {"sessionUpdate": "tool_call_update", "toolCallId": "t1", "status": "completed"},
            {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "R1 "}},
            {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "done"}},
            {"sessionUpdate": "user_message_chunk", "content": {"type": "text", "text": "Q2"}},
            {"sessionUpdate": "tool_call", "toolCallId": "t2", "title": "cat", "status": "completed"},
            {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "R2"}},
        ]
        built = ctrl._build_messages_from_replay(events)
        self.assertEqual([m["role"] for m in built], ["user", "assistant", "user", "assistant"])
        self.assertEqual(len(built[1]["toolCalls"]), 1)
        self.assertEqual(built[1]["toolCalls"][0]["status"], "completed")
        self.assertEqual(built[1]["rawText"], "R1 done")
        self.assertEqual(len(built[3]["toolCalls"]), 1)
        self.assertEqual(built[3]["rawText"], "R2")

    def test_replay_builder_separates_chunks_across_tool_calls(self) -> None:
        import sys
        from PySide6.QtCore import QCoreApplication
        from goomini.controller import GoominiController

        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        ctrl = GoominiController()
        events = [
            {"sessionUpdate": "user_message_chunk", "content": {"type": "text", "text": "Go"}},
            {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "Part 1."}},
            {"sessionUpdate": "tool_call", "toolCallId": "t1", "title": "check", "status": "completed"},
            {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "Part 2."}},
        ]
        built = ctrl._build_messages_from_replay(events)
        self.assertEqual(built[1]["rawText"], "Part 1.\n\nPart 2.")

    def test_extract_plan_steps_and_filter_update_steps(self) -> None:
        upd = {
            "sessionUpdate": "tool_call",
            "toolCallId": "c1",
            "name": "update_steps",
            "args": {
                "steps": [
                    {"status": "done", "title": "Step 1"},
                    {"status": "in_progress", "title": "Step 2"},
                ]
            },
        }
        self.assertTrue(is_update_steps_call(upd))
        steps = extract_plan_steps(upd)
        self.assertEqual(steps, [{"title": "Step 1", "status": "done"}, {"title": "Step 2", "status": "in_progress"}])

    def test_switch_conversation_does_not_cancel_and_buffers_background(self) -> None:
        import sys
        from unittest.mock import MagicMock
        from PySide6.QtCore import QCoreApplication
        from goomini.controller import GoominiController

        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        ctrl = GoominiController()
        ctrl._connected = True
        ctrl._acp = MagicMock()
        ctrl._conversations_model.set_items(
            [
                {"id": "s1", "title": "Conv 1", "cwd": "/tmp", "updatedAt": "2026-12-19T20:00:00Z"},
                {"id": "s2", "title": "Conv 2", "cwd": "/tmp", "updatedAt": "2026-12-19T19:00:00Z"},
            ]
        )
        ctrl._current_session_id = "s1"
        ctrl._messages_model.append_message("user", "Run long task")
        ctrl._active_assistant_row = ctrl._messages_model.append_message("assistant", "Starting...", streaming=True)
        st1 = ctrl._get_session_state("s1")
        st1["busy"] = True
        st1["inflight"] = 1
        ctrl._sync_conversation_badges()

        # Switch away from busy s1 -> s2 must NOT call session_cancel
        ctrl.openConversation("s2")
        ctrl._acp.session_cancel.assert_not_called()
        self.assertFalse(ctrl.busy)
        self.assertTrue(ctrl._is_session_busy("s1"))

        # Background updates for s1 are captured while viewing s2
        ctrl._handle_acp_update("s1", {"sessionUpdate": "agent_thought_chunk", "content": {"type": "text", "text": "Thinking bg"}})
        ctrl._handle_acp_update("s1", {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "More output"}})

        # Switch back to s1 -> restores live messages instantly without calling session_load
        ctrl._acp.session_load.reset_mock()
        ctrl.openConversation("s1")
        ctrl._acp.session_load.assert_not_called()
        self.assertTrue(ctrl.busy)
        self.assertIn("More output", ctrl._messages_model.raw_text(ctrl._active_assistant_row))

    def test_message_queue_enqueue_edit_remove_and_auto_drain(self) -> None:
        import sys
        from unittest.mock import MagicMock
        from PySide6.QtCore import QCoreApplication
        from goomini.controller import GoominiController

        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        ctrl = GoominiController()
        ctrl._connected = True
        ctrl._acp = MagicMock()
        ctrl._current_session_id = "s1"
        st1 = ctrl._get_session_state("s1")
        st1["busy"] = True
        st1["inflight"] = 1

        # Sending while busy queues instead of dropping
        ctrl.sendPrompt("Follow-up 1")
        ctrl.sendPrompt("Follow-up 2")
        ctrl.sendPrompt("Follow-up 3")
        self.assertEqual(ctrl.queuedCount, 3)
        self.assertEqual([q["text"] for q in ctrl.queuedMessages], ["Follow-up 1", "Follow-up 2", "Follow-up 3"])

        # Pop to editor & remove
        restored = ctrl.popQueuedToEditor(ctrl.queuedMessages[1]["id"])
        self.assertEqual(restored, "Follow-up 2")
        ctrl.removeQueuedMessage(ctrl.queuedMessages[1]["id"])
        self.assertEqual([q["text"] for q in ctrl.queuedMessages], ["Follow-up 1"])

        # Pushing queued now dispatches immediately via _dispatch_prompt
        dispatched: list[tuple[str, str, bool]] = []
        ctrl._dispatch_prompt = lambda sid, txt, atts, *, is_hud, immediate_push=False: dispatched.append((sid, txt, immediate_push))
        ctrl.pushQueuedNow(ctrl.queuedMessages[0]["id"])
        self.assertEqual(ctrl.queuedCount, 0)
        self.assertEqual(dispatched, [("s1", "Follow-up 1", True)])

        # Queue another and verify auto-drain when active prompt finishes
        ctrl.sendPrompt("Auto next")
        self.assertEqual(ctrl.queuedCount, 1)
        ctrl._handle_prompt_done("s1", {"stopReason": "end_turn"}, "")
        self.assertEqual(ctrl.queuedCount, 0)
        self.assertEqual(dispatched[-1], ("s1", "Auto next", False))

    def test_hud_quickbar_starts_new_conversation_instead_of_reusing_main(self) -> None:
        import sys
        from unittest.mock import MagicMock
        from PySide6.QtCore import QCoreApplication
        from goomini.controller import GoominiController

        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        ctrl = GoominiController()
        ctrl._connected = True
        ctrl._acp = MagicMock()
        ctrl._current_session_id = "main-sess-1"
        ctrl._current_session_title = "Old Main Chat"
        ctrl._hud_expanded = False

        created: list[str] = []
        dispatched: list[str] = []
        ctrl._create_and_send = lambda txt, atts, *, is_hud: created.append(txt)
        ctrl._dispatch_prompt = lambda sid, txt, atts, *, is_hud, immediate_push=False: dispatched.append(sid)

        # Compact quick bar MUST create a new conversation, not append to main-sess-1
        ctrl.sendHudPrompt("Quick question")
        self.assertEqual(created, ["Quick question"])
        self.assertEqual(dispatched, [])
        self.assertEqual(ctrl._current_session_id, "")

        # Expanded floating chat continues the active conversation
        ctrl._current_session_id = "hud-sess-2"
        ctrl._hud_expanded = True
        ctrl.sendHudPrompt("Follow up")
        self.assertEqual(dispatched, ["hud-sess-2"])

    def test_hud_first_prompt_populates_messages_model_on_gui_thread(self) -> None:
        import sys
        from unittest.mock import MagicMock
        from PySide6.QtCore import QCoreApplication
        from goomini.controller import GoominiController

        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        ctrl = GoominiController()
        ctrl._connected = True
        ctrl._acp = MagicMock()
        ctrl._current_session_id = ""
        ctrl._hud_expanded = False
        ctrl._session_gen = 5

        ctrl._handle_session_created_and_send(
            {"sessionId": "new-hud-1", "configOptions": []},
            "5\x00/tmp",
            "Hello HUD",
            [],
            True,
        )
        self.assertEqual(ctrl._current_session_id, "new-hud-1")
        self.assertEqual(ctrl._hud_session_id, "new-hud-1")
        self.assertEqual(ctrl._messages_model.count(), 2)
        self.assertEqual(ctrl._messages_model.raw_text(0), "Hello HUD")
        self.assertEqual(ctrl._active_assistant_row, 1)

    def test_fork_slash_command_and_session_forked_handler(self) -> None:
        import sys
        from unittest.mock import MagicMock
        from PySide6.QtCore import QCoreApplication
        from goomini.controller import GoominiController

        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        ctrl = GoominiController()
        ctrl._connected = True
        ctrl._acp = MagicMock()
        ctrl._current_session_id = "orig-1"
        ctrl._current_session_title = "My Chat"
        ctrl._messages_model.append_message("user", "Initial question")
        ctrl._messages_model.append_message("assistant", "Initial answer")

        forked_calls: list[str] = []
        ctrl.forkConversation = lambda sid="": forked_calls.append(sid)  # type: ignore[method-assign]
        ctrl.sendPrompt("/fork")
        ctrl.sendHudPrompt("/fork")
        self.assertEqual(forked_calls, ["", ""])

        # Verify _handle_session_forked switches session cleanly and preserves visible messages
        ctrl._session_gen = 9
        ctrl._handle_session_forked(
            {"res": {"sessionId": "fork-2", "configOptions": []}, "messages": ctrl._messages_model.snapshot()},
            "9\x00/tmp\x001",
            "My Chat (fork)",
        )
        self.assertEqual(ctrl._current_session_id, "fork-2")
        self.assertEqual(ctrl._current_session_title, "My Chat (fork)")
        self.assertEqual(ctrl._messages_model.count(), 2)
        self.assertEqual(ctrl._messages_model.raw_text(0), "Initial question")

    def test_extract_questions_and_format_answers(self) -> None:
        upd = {
            "sessionUpdate": "tool_call",
            "toolCallId": "q1",
            "name": "ask_question",
            "title": "Run ask_question",
            "args": {
                "questions": [
                    {
                        "question": "Scope?",
                        "options": ["(Recommended) Full", "Partial"],
                        "is_multi_select": False,
                    },
                    {
                        "question": "Features?",
                        "options": ["Tray", "HUD"],
                        "is_multi_select": True,
                    },
                ]
            },
        }
        self.assertTrue(is_ask_question_call(upd))
        qs = extract_questions(upd)
        self.assertIsNotNone(qs)
        assert qs is not None
        self.assertEqual(len(qs), 2)
        self.assertFalse(qs[0]["isMultiSelect"])
        self.assertTrue(qs[1]["isMultiSelect"])

        reply = format_question_answers([
            {"question": "Scope?", "selected": ["Full"], "other": ""},
            {"question": "Features?", "selected": ["Tray"], "other": "KRunner"},
        ])
        self.assertIn("1. Scope?\n   → Full", reply)
        self.assertIn("2. Features?\n   → Tray ; Autre : KRunner", reply)

        import sys
        from PySide6.QtCore import QCoreApplication
        from goomini.controller import GoominiController

        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        ctrl = GoominiController()
        built = ctrl._build_messages_from_replay([
            {"sessionUpdate": "user_message_chunk", "content": {"type": "text", "text": "Help"}},
            upd,
        ])
        self.assertEqual(len(built[1]["questions"]), 2)
        self.assertFalse(built[1]["questionsAnswered"])
        self.assertEqual(built[1]["toolCalls"], [])

        # Historical ask_question followed by a later message must be marked answered
        built_hist = ctrl._build_messages_from_replay([
            {"sessionUpdate": "user_message_chunk", "content": {"type": "text", "text": "Help"}},
            upd,
            {"sessionUpdate": "user_message_chunk", "content": {"type": "text", "text": "Option 1"}},
            {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "Done!"}},
        ])
        self.assertTrue(built_hist[1]["questionsAnswered"])

    def test_all_subprocess_calls_pass_clean_env(self) -> None:
        """Guard against AppImage LD_LIBRARY_PATH / Qt plugin leaks in child processes."""
        import ast
        from pathlib import Path

        root = Path(__file__).resolve().parent.parent / "goomini"
        missing: list[str] = []
        for py in sorted(root.rglob("*.py")):
            tree = ast.parse(py.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                    if node.func.attr in ("run", "Popen") and isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess":
                        has_env = any(kw.arg == "env" for kw in node.keywords)
                        if not has_env:
                            missing.append(f"{py.name}:{node.lineno}")
        self.assertEqual(missing, [], f"Subprocess calls missing clean env=: {missing}")


if __name__ == "__main__":
    unittest.main()
