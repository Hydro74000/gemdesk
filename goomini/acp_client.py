"""JSON-RPC 2.0 stdio client for `agy acp` (Agent Client Protocol v1)."""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from typing import Any, Callable


class AcpError(RuntimeError):
    """Error returned by the ACP server or transport layer."""

    def __init__(self, message: str, code: int = -1, data: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.data = data


class AcpClient:
    """Thread-safe stdio JSON-RPC 2.0 client for `agy acp`.

    Callbacks are invoked from the reader thread — callers using Qt should
    marshal them onto the GUI thread via queued signals.
    """

    def __init__(
        self,
        agy_binary: str = "agy",
        *,
        sandbox: bool = False,
        extra_args: list[str] | None = None,
        on_update: Callable[[str, dict[str, Any]], None] | None = None,
        on_permission: Callable[[Any, dict[str, Any]], None] | None = None,
        on_stderr: Callable[[str], None] | None = None,
        on_exit: Callable[[int | None], None] | None = None,
    ) -> None:
        self.agy_binary = agy_binary
        self.sandbox = sandbox
        self.extra_args = list(extra_args or [])
        self.on_update = on_update
        self.on_permission = on_permission
        self.on_stderr = on_stderr
        self.on_exit = on_exit

        self._proc: subprocess.Popen[str] | None = None
        self._write_lock = threading.Lock()
        self._pending_lock = threading.Lock()
        self._next_id = 1
        self._pending: dict[Any, tuple[threading.Event, dict[str, Any]]] = {}
        self._pending_permissions: set[Any] = set()
        self._reader_thread: threading.Thread | None = None
        self._stderr_thread: threading.Thread | None = None
        self._closing = False

        self.agent_info: dict[str, Any] = {}
        self.agent_capabilities: dict[str, Any] = {}
        self.auth_methods: list[dict[str, Any]] = []
        self.initialized = False

    @property
    def is_running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def start(self, timeout: float = 15.0) -> dict[str, Any]:
        """Spawn `agy acp` and perform the ACP `initialize` handshake."""
        if self.is_running and self.initialized:
            return {
                "agentInfo": self.agent_info,
                "agentCapabilities": self.agent_capabilities,
                "authMethods": self.auth_methods,
            }
        self._closing = False
        cmd = [self.agy_binary, "acp"]
        if self.sandbox:
            cmd.append("--sandbox")
        cmd.extend(self.extra_args)

        from . import __version__
        from .config import clean_subprocess_env

        env = clean_subprocess_env()
        self._proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
        )
        self._reader_thread = threading.Thread(target=self._read_loop, name="goomini-acp-read", daemon=True)
        self._stderr_thread = threading.Thread(target=self._stderr_loop, name="goomini-acp-err", daemon=True)
        self._reader_thread.start()
        self._stderr_thread.start()

        res = self.request(
            "initialize",
            {
                "protocolVersion": 1,
                "clientCapabilities": {},
                "clientInfo": {"name": "goomini", "version": __version__},
            },
            timeout=timeout,
        )
        self.agent_info = res.get("agentInfo") or {}
        self.agent_capabilities = res.get("agentCapabilities") or {}
        self.auth_methods = res.get("authMethods") or []
        self.initialized = True
        return res

    def stop(self) -> None:
        self._closing = True
        self.initialized = False
        proc = self._proc
        self._proc = None
        self.cancel_all_permissions()
        self._fail_all_pending(AcpError("ACP client stopped"))
        if proc is None:
            return
        try:
            if proc.stdin:
                proc.stdin.close()
        except OSError:
            pass
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    pass
        for stream in (proc.stdout, proc.stderr):
            try:
                if stream:
                    stream.close()
            except OSError:
                pass

    def _send_raw(self, payload: dict[str, Any]) -> None:
        proc = self._proc
        if proc is None or proc.stdin is None or proc.poll() is not None:
            raise AcpError("ACP server is not running")
        line = json.dumps(payload, ensure_ascii=False)
        with self._write_lock:
            try:
                proc.stdin.write(line + "\n")
                proc.stdin.flush()
            except (BrokenPipeError, OSError, ValueError) as exc:
                raise AcpError(f"Failed to write to ACP server: {exc}") from exc

    def request(self, method: str, params: dict[str, Any] | None = None, timeout: float = 30.0) -> dict[str, Any]:
        with self._pending_lock:
            req_id = self._next_id
            self._next_id += 1
            ev = threading.Event()
            box: dict[str, Any] = {}
            self._pending[req_id] = (ev, box)

        msg: dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            msg["params"] = params
        try:
            self._send_raw(msg)
        except Exception:
            with self._pending_lock:
                self._pending.pop(req_id, None)
            raise

        if timeout <= 0:
            ev.wait()
        elif not ev.wait(timeout):
            with self._pending_lock:
                self._pending.pop(req_id, None)
            raise AcpError(f"ACP request '{method}' timed out after {timeout}s")

        if "error" in box:
            err = box["error"]
            if isinstance(err, dict):
                raise AcpError(str(err.get("message", "ACP error")), int(err.get("code", -1)), err.get("data"))
            raise AcpError(str(err))
        result = box.get("result")
        return result if isinstance(result, dict) else {"value": result}

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        msg: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self._send_raw(msg)

    def respond(self, req_id: Any, result: dict[str, Any]) -> None:
        with self._pending_lock:
            self._pending_permissions.discard(req_id)
        self._send_raw({"jsonrpc": "2.0", "id": req_id, "result": result})

    def respond_error(self, req_id: Any, code: int, message: str) -> None:
        with self._pending_lock:
            self._pending_permissions.discard(req_id)
        self._send_raw({"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}})

    def reply_permission(self, req_id: Any, option_id: str | None) -> None:
        """Reply to a `session/request_permission` call."""
        if option_id:
            outcome: dict[str, Any] = {"outcome": "selected", "optionId": option_id}
        else:
            outcome = {"outcome": "cancelled"}
        self.respond(req_id, {"outcome": outcome})

    def cancel_all_permissions(self) -> None:
        with self._pending_lock:
            ids = list(self._pending_permissions)
            self._pending_permissions.clear()
        for req_id in ids:
            try:
                self._send_raw({"jsonrpc": "2.0", "id": req_id, "result": {"outcome": {"outcome": "cancelled"}}})
            except AcpError:
                pass

    def _fail_all_pending(self, error: AcpError) -> None:
        with self._pending_lock:
            pending = list(self._pending.values())
            self._pending.clear()
        for ev, box in pending:
            box["error"] = {"code": error.code, "message": str(error)}
            ev.set()

    def _read_loop(self) -> None:
        proc = self._proc
        if proc is None or proc.stdout is None:
            return
        try:
            for raw_line in proc.stdout:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    if self.on_stderr:
                        self.on_stderr(f"Invalid JSON from ACP: {line[:200]}")
                    continue
                self._dispatch_message(msg)
        finally:
            code = proc.poll()
            self.initialized = False
            if not self._closing:
                self._fail_all_pending(AcpError(f"ACP server exited unexpectedly (code={code})"))
                if self.on_exit:
                    self.on_exit(code)

    def _stderr_loop(self) -> None:
        proc = self._proc
        if proc is None or proc.stderr is None:
            return
        for raw_line in proc.stderr:
            line = raw_line.strip()
            if line and self.on_stderr:
                self.on_stderr(line)

    def _dispatch_message(self, msg: dict[str, Any]) -> None:
        msg_id = msg.get("id")
        method = msg.get("method")

        # Server response to our request
        if method is None and msg_id is not None:
            with self._pending_lock:
                entry = self._pending.pop(msg_id, None)
            if entry is None:
                return
            ev, box = entry
            if "error" in msg:
                box["error"] = msg["error"]
            else:
                box["result"] = msg.get("result")
            ev.set()
            return

        # Server notification
        if method is not None and msg_id is None:
            params = msg.get("params") or {}
            if method == "session/update" and self.on_update:
                session_id = str(params.get("sessionId", ""))
                update = params.get("update") or {}
                self.on_update(session_id, update)
            return

        # Server-to-client request
        if method is not None and msg_id is not None:
            params = msg.get("params") or {}
            if method == "session/request_permission":
                with self._pending_lock:
                    self._pending_permissions.add(msg_id)
                if self.on_permission:
                    self.on_permission(msg_id, params)
                else:
                    self.reply_permission(msg_id, None)
            else:
                self.respond_error(msg_id, -32601, f"Unsupported client method: {method}")

    # ── High-level ACP session methods ────────────────────────────────────

    def session_new(self, cwd: str, mcp_servers: list[dict[str, Any]] | None = None, timeout: float = 30.0) -> dict[str, Any]:
        return self.request("session/new", {"cwd": cwd, "mcpServers": mcp_servers or []}, timeout=timeout)

    def session_list(self, cwd: str | None = None, timeout: float = 20.0) -> list[dict[str, Any]]:
        params: dict[str, Any] = {}
        if cwd:
            params["cwd"] = cwd
        res = self.request("session/list", params, timeout=timeout)
        sessions = res.get("sessions")
        return sessions if isinstance(sessions, list) else []

    def session_load(self, session_id: str, cwd: str, mcp_servers: list[dict[str, Any]] | None = None, timeout: float = 30.0) -> dict[str, Any]:
        return self.request(
            "session/load",
            {"sessionId": session_id, "cwd": cwd, "mcpServers": mcp_servers or []},
            timeout=timeout,
        )

    def session_resume(self, session_id: str, cwd: str, mcp_servers: list[dict[str, Any]] | None = None, timeout: float = 30.0) -> dict[str, Any]:
        return self.request(
            "session/resume",
            {"sessionId": session_id, "cwd": cwd, "mcpServers": mcp_servers or []},
            timeout=timeout,
        )

    def session_fork(self, session_id: str, cwd: str, mcp_servers: list[dict[str, Any]] | None = None, timeout: float = 30.0) -> dict[str, Any]:
        return self.request(
            "session/fork",
            {"sessionId": session_id, "cwd": cwd, "mcpServers": mcp_servers or []},
            timeout=timeout,
        )

    def session_close(self, session_id: str, timeout: float = 10.0) -> dict[str, Any]:
        return self.request("session/close", {"sessionId": session_id}, timeout=timeout)

    def session_set_config_option(self, session_id: str, config_id: str, value: str, timeout: float = 15.0) -> dict[str, Any]:
        return self.request(
            "session/set_config_option",
            {"sessionId": session_id, "configId": config_id, "value": value},
            timeout=timeout,
        )

    def session_set_mode(self, session_id: str, mode_id: str, timeout: float = 15.0) -> dict[str, Any]:
        return self.request(
            "session/set_mode",
            {"sessionId": session_id, "modeId": mode_id},
            timeout=timeout,
        )

    def session_prompt(self, session_id: str, prompt_blocks: list[dict[str, Any]], timeout: float = 0.0) -> dict[str, Any]:
        return self.request(
            "session/prompt",
            {"sessionId": session_id, "prompt": prompt_blocks},
            timeout=timeout,
        )

    def session_cancel(self, session_id: str) -> None:
        self.cancel_all_permissions()
        self.notify("session/cancel", {"sessionId": session_id})


def wait_until(predicate: Callable[[], bool], timeout: float = 5.0, interval: float = 0.05) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()
