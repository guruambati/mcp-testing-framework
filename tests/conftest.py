"""conftest.py — shared fixtures for MCP testing framework."""

import pytest
from src.server.mock_mcp_server import MockMCPServer
from src.server.tool_registry   import ToolRegistry, ALL_TOOLS
from src.client.mcp_client      import MCPTestClient
from src.protocol.validator     import MCPProtocolValidator
from src.protocol.types         import MCPRequest


@pytest.fixture
def registry():
    return ToolRegistry()

@pytest.fixture
def server():
    return MockMCPServer()

@pytest.fixture
def server_no_side_effects():
    return MockMCPServer(allow_side_effects=False)

@pytest.fixture
def validator():
    return MCPProtocolValidator()

@pytest.fixture
def client(server):
    """Initialized client — ready to call tools."""
    c = MCPTestClient(server)
    c.initialize()
    c.list_tools()   # prime cache
    return c

@pytest.fixture
def raw_client(server):
    """Uninitialized client — for testing init flow."""
    return MCPTestClient(server)

@pytest.fixture
def se_client(server_no_side_effects):
    """Client connected to side-effect-disabled server."""
    c = MCPTestClient(server_no_side_effects)
    c.initialize()
    return c
