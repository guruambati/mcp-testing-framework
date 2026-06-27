"""test_tool_invocation.py — 14 tests for tool invocation contracts."""

import pytest
from src.protocol.types import ToolResult


class TestToolInvocation:

    # ── Browser tools ─────────────────────────────────────────

    def test_browser_navigate_returns_ok(self, client):
        resp = client.call_tool("browser_navigate", {"url": "https://example.com"})
        assert resp.ok

    def test_browser_navigate_result_has_url(self, client):
        result = client.call_tool_result("browser_navigate", {"url": "https://example.com"})
        assert result is not None
        assert result.json_data["url"] == "https://example.com"

    def test_browser_navigate_status_200(self, client):
        result = client.call_tool_result("browser_navigate", {"url": "https://example.com"})
        assert result.json_data["status"] == 200

    def test_browser_screenshot_returns_base64(self, client):
        result = client.call_tool_result("browser_screenshot", {"format": "png"})
        assert result is not None
        assert "base64" in result.json_data

    def test_browser_click_returns_clicked_true(self, client):
        result = client.call_tool_result("browser_click", {"selector": "#submit-btn"})
        assert result.json_data["clicked"] is True

    # ── File tools ────────────────────────────────────────────

    def test_file_read_returns_content(self, client):
        result = client.call_tool_result("file_read", {"path": "/tmp/test.txt"})
        assert result is not None
        assert result.text
        assert "/tmp/test.txt" in result.text

    def test_file_write_returns_bytes_written(self, client):
        content = "Hello, MCP testing!"
        result  = client.call_tool_result("file_write", {
            "path": "/tmp/out.txt", "content": content
        })
        assert result.json_data["bytes_written"] == len(content)
        assert result.json_data["success"] is True

    def test_file_list_returns_entries(self, client):
        result = client.call_tool_result("file_list_directory", {"path": "/tmp"})
        assert isinstance(result.json_data["entries"], list)
        assert result.json_data["count"] > 0

    # ── API tools ─────────────────────────────────────────────

    def test_api_http_get_returns_200(self, client):
        result = client.call_tool_result("api_http_request", {
            "url": "https://api.example.com/data", "method": "GET"
        })
        assert result.json_data["status"] == 200

    def test_api_search_returns_results(self, client):
        result = client.call_tool_result("api_search_web", {
            "query": "MCP testing", "max_results": 3
        })
        assert len(result.json_data["results"]) == 3

    def test_api_search_max_results_capped_at_10(self, client):
        result = client.call_tool_result("api_search_web", {
            "query": "test", "max_results": 50
        })
        assert len(result.json_data["results"]) <= 10

    # ── Compute tools ─────────────────────────────────────────

    def test_compute_expression(self, client):
        result = client.call_tool_result("compute_evaluate_expression",
                                          {"expression": "2 + 2"})
        assert result.json_data["result"] == 4

    def test_compute_python_eval(self, client):
        result = client.call_tool_result("compute_run_python", {"code": "3 * 7"})
        assert result.json_data["result"] == 21

    # ── Audit log ─────────────────────────────────────────────

    def test_invocations_recorded_in_audit_log(self, client):
        client.server if hasattr(client, "server") else None
        before = len(client._server.audit_log)
        client.call_tool("browser_navigate", {"url": "https://example.com"})
        assert len(client._server.audit_log) == before + 1
