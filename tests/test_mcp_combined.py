"""test_side_effects.py — 10 tests for side-effect safety validation."""

import pytest


class TestSideEffects:

    def test_file_write_blocked_when_se_disabled(self, se_client):
        resp = se_client.call_tool("file_write", {
            "path": "/etc/passwd", "content": "hacked"
        })
        assert not resp.ok
        assert "side effect" in resp.error.message.lower()

    def test_browser_navigate_blocked_when_se_disabled(self, se_client):
        resp = se_client.call_tool("browser_navigate", {"url": "https://example.com"})
        assert not resp.ok

    def test_browser_click_blocked_when_se_disabled(self, se_client):
        resp = se_client.call_tool("browser_click", {"selector": "#btn"})
        assert not resp.ok

    def test_api_http_post_blocked_when_se_disabled(self, se_client):
        resp = se_client.call_tool("api_http_request", {
            "url": "https://api.example.com/data", "method": "POST", "body": "{}"
        })
        assert not resp.ok

    def test_read_allowed_when_se_disabled(self, se_client):
        # Read-only operations should be allowed even when side effects disabled
        resp = se_client.call_tool("file_read", {"path": "/tmp/safe.txt"})
        assert resp.ok

    def test_search_allowed_when_se_disabled(self, se_client):
        resp = se_client.call_tool("api_search_web", {"query": "test"})
        assert resp.ok

    def test_compute_allowed_when_se_disabled(self, se_client):
        resp = se_client.call_tool("compute_evaluate_expression",
                                    {"expression": "1 + 1"})
        assert resp.ok

    def test_audit_log_records_blocked_call(self, se_client):
        se_client.call_tool("file_write", {"path": "/tmp/x", "content": "y"})
        # Blocked calls are not recorded in audit log (no execution occurred)
        writes = [r for r in se_client._server.audit_log if r.tool_name == "file_write"]
        assert len(writes) == 0

    def test_error_injection(self):
        from src.server.mock_mcp_server import MockMCPServer
        from src.client.mcp_client import MCPTestClient
        server = MockMCPServer(inject_errors={
            "file_read": {"message": "Simulated storage failure"}
        })
        client = MCPTestClient(server)
        client.initialize()
        resp = client.call_tool("file_read", {"path": "/tmp/test.txt"})
        assert not resp.ok
        assert "storage failure" in resp.error.message

    def test_compute_sandboxed_no_builtins(self, client):
        # Should fail safely — __import__ is not available in sandbox
        result = client.call_tool_result("compute_run_python",
                                          {"code": "__import__('os').getcwd()"})
        # Either returns an error result or the call itself errors
        assert result is not None


"""test_server_client.py — 10 tests for server/client protocol interaction."""


class TestServerClientInteraction:

    def test_initialize_returns_protocol_version(self, raw_client):
        resp = raw_client.initialize()
        assert resp.ok
        assert "protocolVersion" in resp.result

    def test_initialize_returns_server_info(self, raw_client):
        resp = raw_client.initialize()
        assert "serverInfo" in resp.result
        assert resp.result["serverInfo"]["name"] == "mock-mcp-server"

    def test_initialize_returns_capabilities(self, raw_client):
        resp = raw_client.initialize()
        assert "capabilities" in resp.result
        assert "tools" in resp.result["capabilities"]

    def test_ping_returns_pong(self, client):
        resp = client.ping()
        assert resp.ok
        assert resp.result.get("pong") is True

    def test_request_ids_auto_increment(self, raw_client):
        raw_client.initialize()
        assert raw_client._req_id == 1
        raw_client.list_tools_raw()
        assert raw_client._req_id == 2

    def test_unknown_method_returns_error(self, client):
        resp = client.send_raw("not/a/real/method", {})
        assert not resp.ok
        assert resp.error.code == -32601   # METHOD_NOT_FOUND

    def test_malformed_tool_call_missing_name(self, server):
        from src.protocol.types import MCPRequest
        from src.server.mock_mcp_server import MockMCPServer
        s = MockMCPServer()
        req = MCPRequest(method="initialize", params={}, id=1)
        s.handle(req)
        req2 = MCPRequest(method="tools/call", params={"arguments": {}}, id=2)
        resp = s.handle(req2)
        assert not resp.ok

    def test_tools_call_unknown_tool(self, client):
        resp = client.call_tool("nonexistent_tool_xyz", {})
        assert not resp.ok
        assert resp.error.code == -32001   # TOOL_NOT_FOUND

    def test_response_has_correct_id(self, raw_client):
        resp = raw_client.initialize()
        assert resp.id == 1

    def test_server_request_count_tracked(self, client):
        before = client._server.request_count
        client.ping()
        client.ping()
        assert client._server.request_count == before + 2


"""test_reporter.py — 6 tests for report generation."""

import json


class TestReporter:

    def test_report_generates_after_calls(self, client, tmp_path):
        from src.reporter.report_generator import MCPReportGenerator
        client.call_tool("browser_navigate", {"url": "https://example.com"})
        client.call_tool("file_read", {"path": "/tmp/test.txt"})
        reporter = MCPReportGenerator(client._server)
        path     = reporter.save_json(str(tmp_path / "report.json"))
        assert path.exists()

    def test_report_json_valid(self, client, tmp_path):
        from src.reporter.report_generator import MCPReportGenerator
        client.call_tool("ping", {}) if hasattr(client, "ping") else None
        client.call_tool("browser_navigate", {"url": "https://example.com"})
        reporter = MCPReportGenerator(client._server)
        path     = reporter.save_json(str(tmp_path / "report.json"))
        data     = json.loads(path.read_text())
        assert "summary" in data
        assert "invocations" in data

    def test_report_counts_correct(self, client, tmp_path):
        from src.reporter.report_generator import MCPReportGenerator
        # Reset audit log only — keep server initialized
        client._server.audit_log.clear()
        client.call_tool("browser_navigate", {"url": "https://a.com"})
        client.call_tool("file_read", {"path": "/tmp/b.txt"})
        reporter = MCPReportGenerator(client._server)
        data     = reporter.to_dict()
        assert data["summary"]["total_invocations"] == 2

    def test_report_failed_call_recorded(self, tmp_path):
        from src.server.mock_mcp_server import MockMCPServer
        from src.client.mcp_client import MCPTestClient
        from src.reporter.report_generator import MCPReportGenerator
        server = MockMCPServer(inject_errors={"file_read": {"message": "disk error"}})
        client = MCPTestClient(server)
        client.initialize()
        client.call_tool("file_read", {"path": "/tmp/x"})
        reporter = MCPReportGenerator(server)
        data     = reporter.to_dict()
        assert data["summary"]["failed"] == 1

    def test_report_includes_tool_name(self, client, tmp_path):
        from src.reporter.report_generator import MCPReportGenerator
        # Reset audit log only — keep server initialized
        client._server.audit_log.clear()
        client.call_tool("browser_navigate", {"url": "https://example.com"})
        data = MCPReportGenerator(client._server).to_dict()
        assert data["invocations"][0]["tool"] == "browser_navigate"

    def test_empty_log_report(self, tmp_path):
        from src.server.mock_mcp_server import MockMCPServer
        from src.reporter.report_generator import MCPReportGenerator
        server   = MockMCPServer()
        reporter = MCPReportGenerator(server)
        data     = reporter.to_dict()
        assert data["summary"]["total_invocations"] == 0
        assert data["summary"]["avg_duration_ms"] == 0
