"""Unit tests for Qt list models."""

from __future__ import annotations

import unittest

from gemdesk.models import ConversationsModel, extract_plan_steps, is_update_steps_call, update_tool_call_entry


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
        from gemdesk.controller import GemdeskController

        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        ctrl = GemdeskController()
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
        from gemdesk.controller import GemdeskController

        _app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        ctrl = GemdeskController()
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


if __name__ == "__main__":
    unittest.main()
