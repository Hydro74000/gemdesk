"""Unit tests for Qt list models."""

from __future__ import annotations

import unittest

from gemdesk.models import ConversationsModel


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


if __name__ == "__main__":
    unittest.main()
