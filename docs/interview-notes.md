# Interview Notes — MCP Testing Framework

## What I Built

A protocol-level testing framework for the Model Context Protocol (MCP) —
the JSON-RPC 2.0 based standard that Anthropic, OpenAI, and major AI IDEs
(Cursor, Windsurf, Claude Code, GitHub Copilot) use to connect LLMs to tools.

The framework includes an in-process mock MCP server implementing the full
protocol (initialize, tools/list, tools/call, ping), a test client, a protocol
validator, 10 tool definitions across four categories (browser, file, API, compute),
side-effect safety controls, and 66 tests covering discovery, invocation, schema
validation, and server/client interaction.

## The One-Line Distinction

> `agent-tool-call-testing-framework` = "Does the agent pick the right tool?"
> `mcp-testing-framework` = "Does the MCP server expose its contract correctly?"

## Interview Q&A

**"What is MCP?"**
> MCP is the Model Context Protocol — an open standard from Anthropic (released
> Nov 2024) that defines how LLMs communicate with tool servers. It uses JSON-RPC
> 2.0 as the transport. A client (the LLM or IDE) sends requests; a server exposes
> tools via `tools/list` and executes them via `tools/call`. The server advertises
> its capabilities during an `initialize` handshake. It's now implemented by Claude,
> Cursor, Windsurf, Claude Code, and GitHub Copilot.

**"Why does MCP need its own test framework?"**
> Because MCP servers are software that needs to honour a protocol contract. If
> a server's `tools/list` response is missing a required field, or if `tools/call`
> doesn't validate input parameters before executing, or if mutating tools aren't
> blocked in sandboxed environments — those are bugs. They need systematic testing,
> not just manual verification.

**"What's the most interesting test in here?"**
> The side-effect safety tests. An MCP server in a production AI system needs to
> distinguish between read-only operations (file reads, searches) and mutating ones
> (file writes, HTTP POSTs, browser clicks). When `allow_side_effects=False`, the
> server must block mutating tools with a specific error code while still allowing
> read operations. Testing that boundary explicitly — and verifying the correct
> JSON-RPC error code comes back — is the kind of safety contract most teams
> never explicitly verify.

**"How would you connect this to a real MCP server?"**
> Swap the MockMCPServer for an HTTP transport layer. The protocol is identical —
> JSON-RPC 2.0 over HTTP or SSE. The client would send the same initialize/tools/list/
> tools/call messages; the assertions would be identical. The mock lets me test the
> full protocol in CI without needing a running server.

## What I Would Add Next

1. SSE (Server-Sent Events) transport layer — real MCP servers use HTTP+SSE
2. Resource testing (resources/list, resources/read) — the other half of MCP
3. Prompt testing (prompts/list, prompts/get)
4. Multi-server federation — testing an MCP gateway that routes to multiple servers
5. Integration with Claude API using real tool calls via the Anthropic SDK
