"""
mock_mcp_server.py
==================
MockMCPServer — an in-process MCP server implementing the full JSON-RPC 2.0
based MCP protocol. No network calls, no real side effects, fully deterministic.

Implements:
  initialize       : handshake + capability advertisement
  tools/list       : tool catalogue discovery
  tools/call       : tool invocation with schema validation + sandboxed execution
  ping             : liveness check

Side-effect tracking:
  All tool invocations are recorded in an audit log.
  Tools with real I/O (file_write, browser_navigate) are sandboxed —
  they simulate the operation without touching real files or network.
"""

from __future__ import annotations

import math
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from src.protocol.types import (
    MCPRequest, MCPResponse, MCPError, MCPErrorCode,
    ToolResult, ServerCapabilities, ServerInfo
)
from src.protocol.validator import MCPProtocolValidator
from src.server.tool_registry import ToolRegistry, ALL_TOOLS


@dataclass
class ToolInvocationRecord:
    """Audit log entry for a single tool call."""
    invocation_id: str
    tool_name:     str
    arguments:     dict
    result:        ToolResult | None
    error:         str | None
    duration_ms:   float
    timestamp:     float = field(default_factory=time.time)

    @property
    def succeeded(self) -> bool:
        return self.error is None


class MockMCPServer:
    """
    In-process MCP server for testing.

    Handles the full MCP message lifecycle:
      1. Client sends initialize → server responds with capabilities
      2. Client sends tools/list → server returns tool catalogue
      3. Client sends tools/call → server validates + executes + returns result
      4. All calls are recorded in audit_log

    Configurable:
      inject_errors: dict of tool_name → error to inject (for negative testing)
      allow_side_effects: if False, blocks write/mutating operations
    """

    SERVER_INFO = ServerInfo(name="mock-mcp-server", version="1.0.0")
    PROTOCOL_VERSION = "2024-11-05"

    def __init__(self,
                 registry: ToolRegistry | None = None,
                 inject_errors: dict[str, dict] | None = None,
                 allow_side_effects: bool = True):
        self._registry        = registry or ToolRegistry()
        self._inject_errors   = inject_errors or {}
        self._allow_se        = allow_side_effects
        self._validator       = MCPProtocolValidator()
        self._initialized     = False
        self.audit_log:       list[ToolInvocationRecord] = []
        self._request_count   = 0

    # ── Main dispatch ──────────────────────────────────────────

    def handle(self, request: MCPRequest) -> MCPResponse:
        """Route an MCP request to the appropriate handler."""
        self._request_count += 1

        # Validate request envelope
        report = self._validator.validate_request(request)
        if not report.passed:
            return self._error(
                request.id,
                MCPErrorCode.INVALID_REQUEST,
                f"Invalid request: {report.errors[0].message}",
            )

        handlers = {
            "initialize":   self._handle_initialize,
            "ping":         self._handle_ping,
            "tools/list":   self._handle_tools_list,
            "tools/call":   self._handle_tools_call,
        }

        handler = handlers.get(request.method)
        if handler is None:
            return self._error(
                request.id,
                MCPErrorCode.METHOD_NOT_FOUND,
                f"Method '{request.method}' not implemented",
            )

        return handler(request)

    # ── Handlers ──────────────────────────────────────────────

    def _handle_initialize(self, req: MCPRequest) -> MCPResponse:
        self._initialized = True
        caps = ServerCapabilities(tools=True, resources=False, prompts=False, logging=True)
        return MCPResponse(
            id     = req.id,
            result = {
                "protocolVersion": self.PROTOCOL_VERSION,
                "serverInfo":      self.SERVER_INFO.to_dict(),
                "capabilities":    caps.to_dict(),
            },
        )

    def _handle_ping(self, req: MCPRequest) -> MCPResponse:
        return MCPResponse(id=req.id, result={"pong": True, "timestamp": time.time()})

    def _handle_tools_list(self, req: MCPRequest) -> MCPResponse:
        if not self._initialized:
            return self._error(
                req.id,
                MCPErrorCode.INVALID_REQUEST,
                "Server not initialized. Call initialize first.",
            )
        tools = self._registry.list_tools()
        return MCPResponse(
            id     = req.id,
            result = {
                "tools": [t.to_dict() for t in tools],
                "total": len(tools),
            },
        )

    def _handle_tools_call(self, req: MCPRequest) -> MCPResponse:
        if not self._initialized:
            return self._error(
                req.id, MCPErrorCode.INVALID_REQUEST,
                "Server not initialized.",
            )

        tool_name = req.params.get("name", "")
        arguments = req.params.get("arguments", {})

        # Tool exists?
        tool = self._registry.get_tool(tool_name)
        if tool is None:
            return self._error(
                req.id, MCPErrorCode.TOOL_NOT_FOUND,
                f"Tool '{tool_name}' not found. "
                f"Available: {[t.name for t in self._registry.list_tools()]}",
            )

        # Input schema validation
        input_report = self._validator.validate_tool_input(tool, arguments)
        if not input_report.passed:
            return self._error(
                req.id, MCPErrorCode.TOOL_INPUT_ERROR,
                f"Invalid arguments: {input_report.errors[0].message}",
            )

        # Side-effect check
        if not self._allow_se and self._is_mutating(tool_name):
            return self._error(
                req.id, MCPErrorCode.SIDE_EFFECT_BLOCKED,
                f"Tool '{tool_name}' is a mutating operation and side effects are disabled.",
            )

        # Error injection
        if tool_name in self._inject_errors:
            err = self._inject_errors[tool_name]
            self._record(tool_name, arguments, None,
                         err.get("message", "injected error"), 0.0)
            return self._error(req.id, MCPErrorCode.INTERNAL_ERROR, err["message"])

        # Execute
        t0 = time.perf_counter()
        result = self._execute(tool_name, arguments)
        ms = round((time.perf_counter() - t0) * 1000, 3)

        self._record(tool_name, arguments, result, None, ms)

        return MCPResponse(id=req.id, result=result.to_dict())

    # ── Tool execution (sandboxed) ─────────────────────────────

    def _execute(self, tool_name: str, args: dict) -> ToolResult:
        """Route to sandboxed executor. No real I/O."""

        if tool_name == "browser_navigate":
            url = args["url"]
            return ToolResult(content=[
                {"type": "text",
                 "text": f"Navigated to {url}"},
                {"type": "json",
                 "data": {"url": url, "status": 200,
                          "title": f"Mock Page — {url}",
                          "load_time_ms": 142}},
            ])

        if tool_name == "browser_screenshot":
            fmt = args.get("format", "png")
            return ToolResult(content=[
                {"type": "text", "text": f"Screenshot captured ({fmt})"},
                {"type": "json", "data": {"format": fmt,
                                           "width": 1280, "height": 720,
                                           "base64": "MOCK_BASE64_DATA"}},
            ])

        if tool_name == "browser_click":
            sel = args["selector"]
            return ToolResult(content=[
                {"type": "text", "text": f"Clicked element matching '{sel}'"},
                {"type": "json", "data": {"selector": sel, "found": True, "clicked": True}},
            ])

        if tool_name == "file_read":
            path = args["path"]
            return ToolResult(content=[
                {"type": "text",  "text": f"Contents of {path}:\nMock file content line 1\nMock file content line 2"},
                {"type": "json",  "data": {"path": path, "size_bytes": 42, "lines": 2}},
            ])

        if tool_name == "file_write":
            path, content = args["path"], args["content"]
            return ToolResult(content=[
                {"type": "text", "text": f"Wrote {len(content)} bytes to {path}"},
                {"type": "json", "data": {"path": path, "bytes_written": len(content),
                                           "success": True}},
            ])

        if tool_name == "file_list_directory":
            path = args["path"]
            return ToolResult(content=[
                {"type": "text", "text": f"Contents of {path}"},
                {"type": "json", "data": {"path": path,
                                           "entries": ["file_a.py", "file_b.txt", "subdir/"],
                                           "count": 3}},
            ])

        if tool_name == "api_http_request":
            url, method = args["url"], args["method"]
            return ToolResult(content=[
                {"type": "text", "text": f"{method} {url} → 200 OK"},
                {"type": "json", "data": {"url": url, "method": method,
                                           "status": 200,
                                           "body": {"mock": True, "data": "response"}}},
            ])

        if tool_name == "api_search_web":
            query = args["query"]
            n     = min(args.get("max_results", 5), 10)
            return ToolResult(content=[
                {"type": "text", "text": f"Search results for '{query}'"},
                {"type": "json", "data": {
                    "query":   query,
                    "results": [
                        {"title": f"Result {i+1} for {query}",
                         "url":   f"https://example.com/result-{i+1}",
                         "snippet": f"Mock snippet {i+1}"}
                        for i in range(n)
                    ],
                }},
            ])

        if tool_name == "compute_run_python":
            code = args["code"]
            try:
                result = eval(compile(code, "<string>", "eval"),
                              {"__builtins__": {}}, {"math": math})
                return ToolResult(content=[
                    {"type": "text", "text": f"Result: {result}"},
                    {"type": "json", "data": {"code": code, "result": result, "success": True}},
                ])
            except Exception as exc:
                return ToolResult(
                    content  = [{"type": "text", "text": f"Error: {exc}"}],
                    is_error = True,
                )

        if tool_name == "compute_evaluate_expression":
            expr = args["expression"]
            try:
                result = eval(expr, {"__builtins__": {}}, {"math": math})
                return ToolResult(content=[
                    {"type": "text", "text": f"{expr} = {result}"},
                    {"type": "json", "data": {"expression": expr, "result": result}},
                ])
            except Exception as exc:
                return ToolResult(
                    content  = [{"type": "text", "text": f"Evaluation error: {exc}"}],
                    is_error = True,
                )

        return ToolResult(content=[{"type": "text", "text": f"Tool '{tool_name}' executed"}])

    # ── Helpers ────────────────────────────────────────────────

    def _error(self, req_id: int, code: MCPErrorCode,
               message: str) -> MCPResponse:
        return MCPResponse(
            id    = req_id,
            error = MCPError(code=code.value, message=message),
        )

    def _record(self, tool_name: str, args: dict,
                result: ToolResult | None, error: str | None,
                ms: float) -> None:
        self.audit_log.append(ToolInvocationRecord(
            invocation_id = str(uuid.uuid4())[:8],
            tool_name     = tool_name,
            arguments     = args,
            result        = result,
            error         = error,
            duration_ms   = ms,
        ))

    @staticmethod
    def _is_mutating(tool_name: str) -> bool:
        mutating = {"file_write", "browser_click", "browser_navigate",
                    "api_http_request"}
        return tool_name in mutating

    def reset(self) -> None:
        self.audit_log.clear()
        self._initialized  = False
        self._request_count = 0

    @property
    def request_count(self) -> int:
        return self._request_count
