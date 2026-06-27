"""
types.py
========
MCP (Model Context Protocol) core types.

Models the JSON-RPC 2.0 based MCP wire format:
  - ToolDefinition   : schema a server exposes for a tool
  - ToolInputSchema  : JSON Schema for tool parameters
  - MCPRequest       : client → server call
  - MCPResponse      : server → client reply
  - MCPError         : error envelope
  - ServerCapabilities: what the server advertises

Reference: https://modelcontextprotocol.io/specification
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


# ── MCP error codes (JSON-RPC + MCP extensions) ───────────────

class MCPErrorCode(Enum):
    PARSE_ERROR       = -32700
    INVALID_REQUEST   = -32600
    METHOD_NOT_FOUND  = -32601
    INVALID_PARAMS    = -32602
    INTERNAL_ERROR    = -32603
    TOOL_NOT_FOUND    = -32001
    TOOL_INPUT_ERROR  = -32002
    PERMISSION_DENIED = -32003
    SIDE_EFFECT_BLOCKED = -32004


# ── Tool schema ───────────────────────────────────────────────

@dataclass
class ToolInputSchema:
    """
    JSON-Schema style parameter definition for a tool.
    MCP requires tools to advertise their input schema explicitly.
    """
    type:       str = "object"
    properties: dict[str, dict] = field(default_factory=dict)
    required:   list[str]       = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "type":       self.type,
            "properties": self.properties,
            "required":   self.required,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "ToolInputSchema":
        return cls(
            type       = d.get("type", "object"),
            properties = d.get("properties", {}),
            required   = d.get("required", []),
        )


@dataclass
class ToolDefinition:
    """
    A tool as advertised by an MCP server.
    Servers expose these via the tools/list method.
    """
    name:        str
    description: str
    input_schema: ToolInputSchema
    category:    str = "general"   # browser | file | api | compute | general

    def to_dict(self) -> dict:
        return {
            "name":        self.name,
            "description": self.description,
            "inputSchema": self.input_schema.to_dict(),
            "category":    self.category,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "ToolDefinition":
        return cls(
            name         = d["name"],
            description  = d.get("description", ""),
            input_schema = ToolInputSchema.from_dict(d.get("inputSchema", {})),
            category     = d.get("category", "general"),
        )


# ── MCP wire messages ─────────────────────────────────────────

@dataclass
class MCPRequest:
    """JSON-RPC 2.0 request envelope used in MCP."""
    method:  str
    params:  dict = field(default_factory=dict)
    id:      int  = 1
    jsonrpc: str  = "2.0"

    def to_dict(self) -> dict:
        return {
            "jsonrpc": self.jsonrpc,
            "id":      self.id,
            "method":  self.method,
            "params":  self.params,
        }


@dataclass
class MCPError:
    code:    int
    message: str
    data:    Any = None

    def to_dict(self) -> dict:
        d = {"code": self.code, "message": self.message}
        if self.data is not None:
            d["data"] = self.data
        return d


@dataclass
class MCPResponse:
    """JSON-RPC 2.0 response envelope."""
    id:      int
    result:  Any      = None
    error:   MCPError | None = None
    jsonrpc: str      = "2.0"

    @property
    def ok(self) -> bool:
        return self.error is None

    def to_dict(self) -> dict:
        d: dict = {"jsonrpc": self.jsonrpc, "id": self.id}
        if self.error:
            d["error"] = self.error.to_dict()
        else:
            d["result"] = self.result
        return d


# ── Tool invocation result ────────────────────────────────────

@dataclass
class ToolResult:
    """The payload returned inside MCPResponse.result for tools/call."""
    content:    list[dict]     # [{type: "text", text: "..."} | {type: "json", ...}]
    is_error:   bool = False

    def to_dict(self) -> dict:
        return {"content": self.content, "isError": self.is_error}

    @property
    def text(self) -> str:
        for item in self.content:
            if item.get("type") == "text":
                return item.get("text", "")
        return ""

    @property
    def json_data(self) -> dict | None:
        for item in self.content:
            if item.get("type") == "json":
                return item.get("data")
        return None


# ── Server capabilities ───────────────────────────────────────

@dataclass
class ServerCapabilities:
    """
    Advertised during MCP handshake (initialize method).
    Tells the client what the server supports.
    """
    tools:      bool = True
    resources:  bool = False
    prompts:    bool = False
    logging:    bool = True

    def to_dict(self) -> dict:
        caps: dict = {}
        if self.tools:     caps["tools"]     = {}
        if self.resources: caps["resources"]  = {}
        if self.prompts:   caps["prompts"]    = {}
        if self.logging:   caps["logging"]    = {}
        return caps


@dataclass
class ServerInfo:
    name:    str = "mock-mcp-server"
    version: str = "1.0.0"

    def to_dict(self) -> dict:
        return {"name": self.name, "version": self.version}
