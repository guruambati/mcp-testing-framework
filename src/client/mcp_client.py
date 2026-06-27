"""
mcp_client.py
=============
MCPTestClient — wraps the server and provides a clean test-facing API.

Handles:
  - Session lifecycle (initialize → use → close)
  - Request ID auto-increment
  - Tool discovery and caching
  - Typed call methods for each MCP method
"""

from __future__ import annotations

from src.protocol.types import MCPRequest, MCPResponse, ToolDefinition
from src.server.mock_mcp_server import MockMCPServer


class MCPTestClient:
    """
    Test client for the MockMCPServer.

    Manages request IDs, session state, and provides a clean API
    for test assertions.

    Usage:
        server = MockMCPServer()
        client = MCPTestClient(server)
        client.initialize()

        tools  = client.list_tools()
        result = client.call_tool("browser_navigate", {"url": "https://example.com"})
        assert result.ok
    """

    def __init__(self, server: MockMCPServer):
        self._server   = server
        self._req_id   = 0
        self._session  = False
        self._tools_cache: list[ToolDefinition] | None = None

    # ── Session ───────────────────────────────────────────────

    def initialize(self, client_info: dict | None = None) -> MCPResponse:
        resp = self._send("initialize", {
            "protocolVersion": "2024-11-05",
            "clientInfo":      client_info or {"name": "mcp-test-client", "version": "1.0.0"},
            "capabilities":    {"tools": {}},
        })
        if resp.ok:
            self._session = True
        return resp

    @property
    def is_initialized(self) -> bool:
        return self._session

    # ── Discovery ─────────────────────────────────────────────

    def list_tools(self, use_cache: bool = False) -> list[ToolDefinition]:
        if use_cache and self._tools_cache is not None:
            return self._tools_cache
        resp = self._send("tools/list", {})
        if not resp.ok:
            return []
        tools = [ToolDefinition.from_dict(t) for t in resp.result.get("tools", [])]
        self._tools_cache = tools
        return tools

    def list_tools_raw(self) -> MCPResponse:
        """Return raw response for protocol-level assertions."""
        return self._send("tools/list", {})

    def get_tool(self, name: str) -> ToolDefinition | None:
        tools = self.list_tools(use_cache=True)
        return next((t for t in tools if t.name == name), None)

    def tool_names(self) -> list[str]:
        return [t.name for t in self.list_tools(use_cache=True)]

    def tools_by_category(self, category: str) -> list[ToolDefinition]:
        return [t for t in self.list_tools(use_cache=True) if t.category == category]

    # ── Invocation ────────────────────────────────────────────

    def call_tool(self, tool_name: str,
                  arguments: dict | None = None) -> MCPResponse:
        return self._send("tools/call", {
            "name":      tool_name,
            "arguments": arguments or {},
        })

    def call_tool_result(self, tool_name: str,
                          arguments: dict | None = None):
        """Call a tool and return the ToolResult (not the full MCPResponse)."""
        from src.protocol.types import ToolResult
        resp = self.call_tool(tool_name, arguments)
        if not resp.ok:
            return None
        content  = resp.result.get("content", [])
        is_error = resp.result.get("isError", False)
        return ToolResult(content=content, is_error=is_error)

    # ── Utility ───────────────────────────────────────────────

    def ping(self) -> MCPResponse:
        return self._send("ping", {})

    def send_raw(self, method: str, params: dict) -> MCPResponse:
        """Send any arbitrary method — for negative/invalid-method tests."""
        return self._send(method, params)

    # ── Internal ──────────────────────────────────────────────

    def _send(self, method: str, params: dict) -> MCPResponse:
        self._req_id += 1
        req = MCPRequest(method=method, params=params, id=self._req_id)
        return self._server.handle(req)
