# Resume Bullets — MCP Testing Framework

## Option A — AI QA Engineer / MCP focus

- Built a protocol-level testing framework for the Model Context Protocol (MCP)
  covering tool discovery (tools/list), schema validation, tool invocation contracts,
  side-effect safety controls, and server/client handshake — 66 tests across 6
  categories, fully runnable without paid API keys

## Option B — Senior SDET / AI-driven testing focus

- Designed an MCP server compliance framework validating JSON-RPC 2.0 protocol
  correctness, tool input schema enforcement, side-effect sandboxing (mutating vs
  read-only tool distinction), and capability negotiation — directly applicable to
  agentic automation ecosystem validation

## Option C — GenAI QA / Framework Architecture focus

- Implemented in-process mock MCP server and test client demonstrating protocol
  architecture knowledge across the full MCP lifecycle (initialize → tools/list →
  tools/call → audit log → JSON report); framework separates protocol-level server
  testing from agent-level orchestration testing

## Talking Point for Optro

> "Most teams testing AI agents focus on the orchestration layer — does the agent
> pick the right tool? I built a separate framework for the protocol layer — does
> the MCP server expose its contract correctly? For Optro's agentic automation
> mandate, both layers need systematic testing, and they require different tooling."
