"""test_schema_validation.py — 14 tests for tool schema and parameter validation."""

import pytest
from src.protocol.types import ToolDefinition, ToolInputSchema
from src.protocol.validator import MCPProtocolValidator


class TestSchemaValidation:

    # ── Tool definition schema ─────────────────────────────────

    def test_valid_tool_definition_passes(self, validator, client):
        tool   = client.get_tool("browser_navigate")
        report = validator.validate_tool_definition(tool)
        assert report.passed

    def test_all_tools_pass_schema_validation(self, validator, client):
        for tool in client.list_tools():
            report = validator.validate_tool_definition(tool)
            assert report.passed, f"{tool.name} failed: {report.errors}"

    def test_empty_name_fails(self, validator):
        tool = ToolDefinition(
            name="", description="test",
            input_schema=ToolInputSchema(type="object", properties={}, required=[])
        )
        report = validator.validate_tool_definition(tool)
        assert not report.passed

    def test_non_object_root_schema_fails(self, validator):
        tool = ToolDefinition(
            name="bad_tool", description="A tool with wrong root type",
            input_schema=ToolInputSchema(type="array", properties={}, required=[])
        )
        report = validator.validate_tool_definition(tool)
        assert not report.passed

    def test_required_field_not_in_properties_fails(self, validator):
        tool = ToolDefinition(
            name="bad_tool", description="Required field missing from properties",
            input_schema=ToolInputSchema(
                type="object",
                properties={"url": {"type": "string"}},
                required=["url", "missing_field"]
            )
        )
        report = validator.validate_tool_definition(tool)
        assert not report.passed

    # ── Input parameter validation ────────────────────────────

    def test_valid_arguments_pass(self, validator, client):
        tool   = client.get_tool("browser_navigate")
        report = validator.validate_tool_input(tool, {"url": "https://example.com"})
        assert report.passed

    def test_missing_required_field_fails(self, validator, client):
        tool   = client.get_tool("browser_navigate")
        report = validator.validate_tool_input(tool, {})   # url is required
        assert not report.passed
        assert any("url" in e.field for e in report.errors)

    def test_wrong_type_fails(self, validator, client):
        tool   = client.get_tool("browser_navigate")
        report = validator.validate_tool_input(tool, {"url": 12345})   # should be string
        assert not report.passed

    def test_enum_violation_fails(self, validator, client):
        tool   = client.get_tool("browser_screenshot")
        report = validator.validate_tool_input(tool, {"format": "bmp"})   # not in enum
        assert not report.passed

    def test_enum_valid_value_passes(self, validator, client):
        tool   = client.get_tool("browser_screenshot")
        report = validator.validate_tool_input(tool, {"format": "png"})
        assert report.passed

    def test_unknown_parameter_is_warning_not_error(self, validator, client):
        tool   = client.get_tool("browser_navigate")
        report = validator.validate_tool_input(
            tool, {"url": "https://example.com", "unknown_param": "value"}
        )
        # unknown params are warnings, not hard errors
        assert report.passed
        assert len(report.warnings) > 0

    # ── Server-level validation ───────────────────────────────

    def test_server_rejects_missing_required_param(self, client):
        resp = client.call_tool("browser_navigate", {})   # url required
        assert not resp.ok
        assert resp.error is not None

    def test_server_rejects_invalid_enum(self, client):
        resp = client.call_tool("api_http_request", {
            "url": "https://example.com", "method": "INVALID_METHOD"
        })
        assert not resp.ok

    def test_server_rejects_wrong_type(self, client):
        resp = client.call_tool("api_search_web", {
            "query": "test", "max_results": "not-a-number"
        })
        assert not resp.ok
