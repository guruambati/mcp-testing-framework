# MCP Testing Framework

![CI](https://github.com/guruambati/mcp-testing-framework/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11-blue)
![Tests](https://img.shields.io/badge/tests-66-brightgreen)
![Type](https://img.shields.io/badge/type-Advanced%20AI%20QA-red)
![Protocol](https://img.shields.io/badge/MCP-2024--11--05-orange)

A **protocol-level testing framework for the Model Context Protocol (MCP)** —
the open standard from Anthropic that enables LLMs to interact with tools,
files, APIs, and browser automation in a structured, verifiable way.

> **Why this matters in 2026:** MCP is now the standard tool-calling protocol
> used by Claude, Cursor, Windsurf, GitHub Copilot, and every major AI IDE.
> Testing MCP servers is a new, real engineering discipline — and this framework
> demonstrates it systematically.

---

## What This Tests

| Layer | What's Validated | Tests |
|-------|-----------------|-------|
| Tool Discovery | `tools/list` returns correct catalogue, schemas, categories | 12 |
| Tool Invocation | Each tool returns correct output contract across all categories | 14 |
| Schema Validation | Input params match tool schema, type checking, enum validation | 14 |
| Side-Effect Safety | Mutating tools blocked when disabled, read-only always allowed | 10 |
| Server/Client Protocol | Initialize handshake, capability negotiation, error codes, IDs | 10 |
| Report Generation | JSON + console reports, invocation audit log, error tracking | 6 |

**Total: 66 tests — all runnable locally, no paid API keys required.**

---

## How This Differs From agent-tool-call-testing-framework

```
agent-tool-call-testing-framework   →  "Does the AGENT pick the right tool?"
mcp-testing-framework               →  "Does the MCP SERVER expose its contract correctly?"
```

| Concern | agent-tool-call | mcp-testing |
|---------|----------------|-------------|
| Tool dispatch logic | ✅ Core | Not the focus |
| Tool schema validation | ❌ Not explicit | ✅ Core |
| Protocol handshake (initialize) | ❌ No | ✅ Core |
| Tool discovery (tools/list) | ❌ No | ✅ Core |
| Side-effect safety controls | ✅ Idempotency | ✅ Sandboxing |
| JSON-RPC error codes | ❌ No | ✅ Core |
| Server capability negotiation | ❌ No | ✅ Core |

---

## Architecture

```mermaid
flowchart TD
    A[MCPTestClient] -->|JSON-RPC requests| B[MockMCPServer]
    B --> C[ToolRegistry\n10 tools across 4 categories]
    B --> D[MCPProtocolValidator\nrequest + schema validation]
    B --> E[Sandboxed Executors\nbrowser · file · api · compute]
    B --> F[Audit Log\nevery invocation recorded]
    C & D & E & F --> G[MCPResponse]
    G --> H[Test Assertions]
    F --> I[MCPReportGenerator]
    I --> J[JSON Report]
    I --> K[Console Summary]
```

---

## Tool Catalogue

```
browser_navigate        browser  → navigate to URL, return title + status
browser_screenshot      browser  → capture page, return format + dimensions
browser_click           browser  → click CSS selector, confirm interaction
file_read               file     → read file, return content + metadata
file_write              file     → write file, return bytes written
file_list_directory     file     → list directory entries
api_http_request        api      → make GET/POST/PUT/DELETE, return status + body
api_search_web          api      → search query, return result list
compute_run_python      compute  → eval Python expression (sandboxed)
compute_evaluate_expr   compute  → eval math expression
```

---

## Setup

```bash
git clone https://github.com/guruambati/mcp-testing-framework.git
cd mcp-testing-framework
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

## Run Tests

```bash
# All 66 tests
pytest

# With coverage
pytest --cov=src --cov-report=term-missing

# Specific test files
pytest tests/test_tool_discovery.py -v
pytest tests/test_schema_validation.py -v
pytest tests/test_mcp_combined.py::TestSideEffects -v

# Generate JSON report (from Python)
python -c "
from src.server.mock_mcp_server import MockMCPServer
from src.client.mcp_client import MCPTestClient
from src.reporter.report_generator import MCPReportGenerator

server = MockMCPServer()
client = MCPTestClient(server)
client.initialize()
client.call_tool('browser_navigate', {'url': 'https://example.com'})
client.call_tool('file_read', {'path': '/tmp/test.txt'})
MCPReportGenerator(server).print_summary()
MCPReportGenerator(server).save_json('reports/demo.json')
"
```

---

## Sample Output

```
tests/test_tool_discovery.py::TestToolDiscovery::test_list_tools_returns_ok        PASSED
tests/test_tool_discovery.py::TestToolDiscovery::test_each_tool_has_input_schema   PASSED
tests/test_tool_invocation.py::TestToolInvocation::test_browser_navigate_status_200 PASSED
tests/test_schema_validation.py::TestSchemaValidation::test_missing_required_fails  PASSED
tests/test_mcp_combined.py::TestSideEffects::test_file_write_blocked               PASSED
tests/test_mcp_combined.py::TestServerClientInteraction::test_initialize_returns_capabilities PASSED

========== 66 passed in 0.42s ==========
```

---

## Interview Talking Points

**"What is MCP and why does it need testing?"**
> MCP is a JSON-RPC 2.0 based protocol that standardises how LLMs call tools.
> It needs testing at two levels: the agent level (does the model pick the right tool?)
> and the server level (does the server expose its contract correctly?). This framework
> tests the server level — tool discovery, schema compliance, side-effect safety,
> and protocol error codes.

**"How is this different from your agent testing repo?"**
> The agent repo tests orchestration logic. This repo tests protocol compliance.
> Specifically: does `tools/list` return a well-formed catalogue? Does the server
> reject invalid params with the right JSON-RPC error code? Are mutating tools
> blocked when side effects are disabled? Those are server-level concerns the
> agent repo doesn't touch.

**"What's side-effect safety in MCP context?"**
> An MCP server can mark operations as mutating — file writes, browser clicks,
> POST requests. When running in a test or sandboxed environment, those operations
> should be blocked. This framework has a `allow_side_effects=False` mode that
> enforces that boundary and tests that read-only tools still work.

---

## Tech Stack

Python 3.11 · pytest · dataclasses · json · GitHub Actions CI
Zero paid API keys — fully in-process mock server and client
