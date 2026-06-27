"""
tool_registry.py
================
ToolRegistry — defines and manages the mock MCP server's tool catalogue.

Tools span all major MCP tool categories:
  browser  : navigate, screenshot, click
  file     : read_file, write_file, list_directory
  api      : http_request, search_web
  compute  : run_python, evaluate_expression

All tools are safe-by-default: no real I/O, no real network calls.
Side effects are sandboxed and tracked for test assertions.
"""

from __future__ import annotations

from src.protocol.types import ToolDefinition, ToolInputSchema


def _schema(properties: dict, required: list[str] | None = None) -> ToolInputSchema:
    return ToolInputSchema(
        type       = "object",
        properties = properties,
        required   = required or [],
    )


# ── Browser tools ─────────────────────────────────────────────

BROWSER_NAVIGATE = ToolDefinition(
    name        = "browser_navigate",
    description = "Navigate the browser to a given URL and return the page title and status.",
    category    = "browser",
    input_schema = _schema(
        properties = {
            "url":     {"type": "string", "description": "The URL to navigate to"},
            "timeout": {"type": "integer", "description": "Timeout in milliseconds", "default": 5000},
        },
        required = ["url"],
    ),
)

BROWSER_SCREENSHOT = ToolDefinition(
    name        = "browser_screenshot",
    description = "Take a screenshot of the current browser page and return a base64 image.",
    category    = "browser",
    input_schema = _schema(
        properties = {
            "full_page": {"type": "boolean", "description": "Capture full scrollable page"},
            "format":    {"type": "string", "enum": ["png", "jpeg"], "description": "Image format"},
        },
        required = [],
    ),
)

BROWSER_CLICK = ToolDefinition(
    name        = "browser_click",
    description = "Click an element on the current page identified by a CSS selector.",
    category    = "browser",
    input_schema = _schema(
        properties = {
            "selector": {"type": "string", "description": "CSS selector of the element to click"},
            "timeout":  {"type": "integer", "description": "Wait timeout in milliseconds"},
        },
        required = ["selector"],
    ),
)

# ── File tools ────────────────────────────────────────────────

FILE_READ = ToolDefinition(
    name        = "file_read",
    description = "Read the contents of a file at the given path.",
    category    = "file",
    input_schema = _schema(
        properties = {
            "path":     {"type": "string", "description": "Absolute or relative file path"},
            "encoding": {"type": "string", "enum": ["utf-8", "ascii", "latin-1"],
                         "description": "File encoding"},
        },
        required = ["path"],
    ),
)

FILE_WRITE = ToolDefinition(
    name        = "file_write",
    description = "Write content to a file. Creates the file if it does not exist.",
    category    = "file",
    input_schema = _schema(
        properties = {
            "path":    {"type": "string",  "description": "File path to write to"},
            "content": {"type": "string",  "description": "Content to write"},
            "append":  {"type": "boolean", "description": "Append instead of overwrite"},
        },
        required = ["path", "content"],
    ),
)

FILE_LIST = ToolDefinition(
    name        = "file_list_directory",
    description = "List files and directories at a given path.",
    category    = "file",
    input_schema = _schema(
        properties = {
            "path":      {"type": "string",  "description": "Directory path"},
            "recursive": {"type": "boolean", "description": "List recursively"},
            "pattern":   {"type": "string",  "description": "Glob pattern filter e.g. *.py"},
        },
        required = ["path"],
    ),
)

# ── API tools ─────────────────────────────────────────────────

API_HTTP = ToolDefinition(
    name        = "api_http_request",
    description = "Make an HTTP request and return the status code, headers, and body.",
    category    = "api",
    input_schema = _schema(
        properties = {
            "url":     {"type": "string", "description": "Request URL"},
            "method":  {"type": "string", "enum": ["GET", "POST", "PUT", "DELETE", "PATCH"],
                        "description": "HTTP method"},
            "headers": {"type": "object", "description": "Request headers"},
            "body":    {"type": "string", "description": "Request body (for POST/PUT)"},
        },
        required = ["url", "method"],
    ),
)

API_SEARCH = ToolDefinition(
    name        = "api_search_web",
    description = "Search the web and return a list of results with titles and URLs.",
    category    = "api",
    input_schema = _schema(
        properties = {
            "query":      {"type": "string",  "description": "Search query"},
            "max_results":{"type": "integer", "description": "Maximum number of results (1-10)"},
        },
        required = ["query"],
    ),
)

# ── Compute tools ─────────────────────────────────────────────

COMPUTE_PYTHON = ToolDefinition(
    name        = "compute_run_python",
    description = "Execute a Python expression and return the result. Sandboxed — no I/O.",
    category    = "compute",
    input_schema = _schema(
        properties = {
            "code":    {"type": "string", "description": "Python code to evaluate"},
            "timeout": {"type": "integer", "description": "Execution timeout in seconds"},
        },
        required = ["code"],
    ),
)

COMPUTE_EVAL = ToolDefinition(
    name        = "compute_evaluate_expression",
    description = "Evaluate a mathematical or logical expression and return the result.",
    category    = "compute",
    input_schema = _schema(
        properties = {
            "expression": {"type": "string", "description": "Expression to evaluate e.g. '2 + 2'"},
        },
        required = ["expression"],
    ),
)

# ── Registry ──────────────────────────────────────────────────

ALL_TOOLS: list[ToolDefinition] = [
    BROWSER_NAVIGATE, BROWSER_SCREENSHOT, BROWSER_CLICK,
    FILE_READ, FILE_WRITE, FILE_LIST,
    API_HTTP, API_SEARCH,
    COMPUTE_PYTHON, COMPUTE_EVAL,
]


class ToolRegistry:
    """
    Manages the server's tool catalogue.
    Supports lookup by name and filtering by category.
    """

    def __init__(self, tools: list[ToolDefinition] | None = None):
        self._tools: dict[str, ToolDefinition] = {
            t.name: t for t in (tools or ALL_TOOLS)
        }

    def list_tools(self) -> list[ToolDefinition]:
        return list(self._tools.values())

    def get_tool(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def tools_by_category(self, category: str) -> list[ToolDefinition]:
        return [t for t in self._tools.values() if t.category == category]

    def categories(self) -> list[str]:
        return sorted(set(t.category for t in self._tools.values()))

    def register(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool

    def unregister(self, name: str) -> None:
        self._tools.pop(name, None)

    @property
    def tool_count(self) -> int:
        return len(self._tools)
