"""test_tool_discovery.py — 12 tests for MCP tool discovery (tools/list)."""

import pytest
from src.server.tool_registry import ALL_TOOLS


class TestToolDiscovery:

    def test_list_tools_returns_ok(self, client):
        resp = client.list_tools_raw()
        assert resp.ok

    def test_list_tools_returns_all_registered(self, client):
        tools = client.list_tools()
        assert len(tools) == len(ALL_TOOLS)

    def test_each_tool_has_name(self, client):
        for tool in client.list_tools():
            assert tool.name

    def test_each_tool_has_description(self, client):
        for tool in client.list_tools():
            assert tool.description

    def test_each_tool_has_input_schema(self, client):
        for tool in client.list_tools():
            assert tool.input_schema is not None
            assert tool.input_schema.type == "object"

    def test_tool_names_are_unique(self, client):
        names = [t.name for t in client.list_tools()]
        assert len(names) == len(set(names))

    def test_browser_category_present(self, client):
        browser_tools = client.tools_by_category("browser")
        assert len(browser_tools) >= 2

    def test_file_category_present(self, client):
        file_tools = client.tools_by_category("file")
        assert len(file_tools) >= 2

    def test_api_category_present(self, client):
        api_tools = client.tools_by_category("api")
        assert len(api_tools) >= 1

    def test_compute_category_present(self, client):
        compute_tools = client.tools_by_category("compute")
        assert len(compute_tools) >= 1

    def test_get_specific_tool(self, client):
        tool = client.get_tool("browser_navigate")
        assert tool is not None
        assert tool.name == "browser_navigate"

    def test_list_without_init_returns_error(self, raw_client):
        resp = raw_client.list_tools_raw()
        assert not resp.ok
        assert resp.error is not None
