"""Unit tests for AcpClient using a fake stdio JSON-RPC 2.0 server."""

from __future__ import annotations

import os
import stat
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from gemdesk.acp_client import AcpClient, AcpError

FAKE_ACP_SERVER = r'''#!/usr/bin/env python3
import json, sys

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    mid = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}

    if method == "initialize":
        resp = {
            "jsonrpc": "2.0",
            "id": mid,
            "result": {
                "protocolVersion": 1,
                "agentInfo": {"name": "FakeACP", "version": "0.1"},
                "agentCapabilities": {"loadSession": True, "promptCapabilities": {"image": True, "audio": True}},
            },
        }
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()
    elif method == "session/new":
        sys.stdout.write(json.dumps({
            "jsonrpc": "2.0",
            "id": mid,
            "result": {"sessionId": "sess-1", "configOptions": []},
        }) + "\n")
        sys.stdout.flush()
    elif method == "session/list":
        sys.stdout.write(json.dumps({
            "jsonrpc": "2.0",
            "id": mid,
            "result": {"sessions": [{"sessionId": "sess-1", "title": "Demo", "cwd": "/tmp"}]},
        }) + "\n")
        sys.stdout.flush()
    elif method == "session/set_config_option":
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"ok": True}}) + "\n")
        sys.stdout.flush()
    elif method == "session/prompt":
        sid = params.get("sessionId")
        # Emit chunk + tool call + permission request
        sys.stdout.write(json.dumps({
            "jsonrpc": "2.0",
            "method": "session/update",
            "params": {"sessionId": sid, "update": {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "Hello "}}},
        }) + "\n")
        sys.stdout.write(json.dumps({
            "jsonrpc": "2.0",
            "method": "session/update",
            "params": {"sessionId": sid, "update": {"sessionUpdate": "tool_call", "toolCallId": "tc1", "title": "ls", "kind": "execute", "status": "in_progress"}},
        }) + "\n")
        sys.stdout.write(json.dumps({
            "jsonrpc": "2.0",
            "id": "perm-1",
            "method": "session/request_permission",
            "params": {
                "sessionId": sid,
                "title": "Run ls?",
                "options": [{"optionId": "allow_once", "name": "Allow", "kind": "allow_once"}],
            },
        }) + "\n")
        sys.stdout.flush()
        # Wait for client's permission reply
        perm_reply = json.loads(sys.stdin.readline())
        outcome = perm_reply["result"]["outcome"]
        sys.stdout.write(json.dumps({
            "jsonrpc": "2.0",
            "method": "session/update",
            "params": {"sessionId": sid, "update": {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": outcome["outcome"]}}},
        }) + "\n")
        sys.stdout.write(json.dumps({
            "jsonrpc": "2.0",
            "id": mid,
            "result": {"stopReason": "end_turn"},
        }) + "\n")
        sys.stdout.flush()
'''


class TestAcpClient(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.fake_agy = Path(self.tmpdir.name) / "agy"
        self.fake_agy.write_text(FAKE_ACP_SERVER, encoding="utf-8")
        self.fake_agy.chmod(self.fake_agy.stat().st_mode | stat.S_IEXEC)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_full_acp_roundtrip_with_permission(self) -> None:
        updates: list[tuple[str, dict]] = []
        permissions: list[tuple[object, dict]] = []
        client_holder: dict[str, AcpClient] = {}

        def on_perm(req_id, params):
            permissions.append((req_id, params))
            # Reply asynchronously like the UI does
            threading.Thread(
                target=lambda: client_holder["c"].reply_permission(req_id, "allow_once"),
                daemon=True,
            ).start()

        client = AcpClient(
            agy_binary=str(self.fake_agy),
            on_update=lambda sid, upd: updates.append((sid, upd)),
            on_permission=on_perm,
        )
        client_holder["c"] = client
        try:
            init = client.start(timeout=5.0)
            self.assertEqual(init["agentInfo"]["name"], "FakeACP")
            self.assertTrue(client.initialized)

            sess = client.session_new("/tmp", timeout=5.0)
            self.assertEqual(sess["sessionId"], "sess-1")

            sessions = client.session_list(timeout=5.0)
            self.assertEqual(len(sessions), 1)
            self.assertEqual(sessions[0]["title"], "Demo")

            cfg_res = client.session_set_config_option("sess-1", "model", "gemini-4-neon", timeout=5.0)
            self.assertTrue(cfg_res["ok"])

            prompt_res = client.session_prompt("sess-1", [{"type": "text", "text": "hi"}], timeout=5.0)
            self.assertEqual(prompt_res["stopReason"], "end_turn")
            self.assertEqual(len(permissions), 1)
            self.assertEqual(permissions[0][1]["title"], "Run ls?")
            chunks = [u[1]["content"]["text"] for u in updates if u[1].get("sessionUpdate") == "agent_message_chunk"]
            self.assertEqual("".join(chunks), "Hello selected")
        finally:
            client.stop()
            self.assertFalse(client.is_running)

    def test_error_when_not_started(self) -> None:
        client = AcpClient(agy_binary=str(self.fake_agy))
        with self.assertRaises(AcpError):
            client.session_new("/tmp")


if __name__ == "__main__":
    unittest.main()
