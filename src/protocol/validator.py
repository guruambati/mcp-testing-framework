"""
validator.py
============
MCPProtocolValidator — validates MCP wire messages for protocol compliance.

Checks:
  validate_request()         : JSON-RPC 2.0 structure + MCP method whitelist
  validate_response()        : result XOR error, correct envelope
  validate_tool_definition() : required fields, schema structure
  validate_tool_input()      : caller params match tool's inputSchema
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.protocol.types import (
    MCPRequest, MCPResponse, ToolDefinition, ToolInputSchema
)


VALID_MCP_METHODS = {
    "initialize",
    "initialized",
    "tools/list",
    "tools/call",
    "resources/list",
    "resources/read",
    "prompts/list",
    "prompts/get",
    "ping",
    "notifications/message",
}

VALID_CONTENT_TYPES = {"text", "json", "image", "resource"}

VALID_PARAM_TYPES = {"string", "number", "integer", "boolean", "array", "object", "null"}


@dataclass
class ValidationViolation:
    field:   str
    message: str
    severity: str = "ERROR"   # ERROR | WARNING


@dataclass
class ValidationReport:
    passed:     bool
    violations: list[ValidationViolation] = field(default_factory=list)

    def __bool__(self) -> bool:
        return self.passed

    @property
    def errors(self) -> list[ValidationViolation]:
        return [v for v in self.violations if v.severity == "ERROR"]

    @property
    def warnings(self) -> list[ValidationViolation]:
        return [v for v in self.violations if v.severity == "WARNING"]


class MCPProtocolValidator:

    # ── Request validation ────────────────────────────────────

    def validate_request(self, req: MCPRequest) -> ValidationReport:
        violations = []

        if req.jsonrpc != "2.0":
            violations.append(ValidationViolation(
                "jsonrpc", f"Must be '2.0', got '{req.jsonrpc}'"
            ))

        if not isinstance(req.id, (int, str)):
            violations.append(ValidationViolation(
                "id", "Must be a string or integer"
            ))

        if not req.method:
            violations.append(ValidationViolation("method", "Method must not be empty"))
        elif req.method not in VALID_MCP_METHODS:
            violations.append(ValidationViolation(
                "method",
                f"'{req.method}' is not a recognised MCP method. "
                f"Valid: {sorted(VALID_MCP_METHODS)}",
                severity="WARNING",
            ))

        if not isinstance(req.params, dict):
            violations.append(ValidationViolation("params", "Params must be an object"))

        # tools/call specific validation
        if req.method == "tools/call":
            if "name" not in req.params:
                violations.append(ValidationViolation(
                    "params.name", "tools/call requires 'name' parameter"
                ))
            if "arguments" not in req.params:
                violations.append(ValidationViolation(
                    "params.arguments", "tools/call requires 'arguments' parameter"
                ))

        errors = [v for v in violations if v.severity == "ERROR"]
        return ValidationReport(passed=len(errors) == 0, violations=violations)

    # ── Response validation ───────────────────────────────────

    def validate_response(self, resp: MCPResponse) -> ValidationReport:
        violations = []

        if resp.jsonrpc != "2.0":
            violations.append(ValidationViolation("jsonrpc", "Must be '2.0'"))

        if resp.result is not None and resp.error is not None:
            violations.append(ValidationViolation(
                "result/error", "Response must have result XOR error, not both"
            ))

        if resp.result is None and resp.error is None:
            violations.append(ValidationViolation(
                "result/error", "Response must have either result or error"
            ))

        if resp.error:
            if not isinstance(resp.error.code, int):
                violations.append(ValidationViolation("error.code", "Must be integer"))
            if not resp.error.message:
                violations.append(ValidationViolation(
                    "error.message", "Error message must not be empty"
                ))

        errors = [v for v in violations if v.severity == "ERROR"]
        return ValidationReport(passed=len(errors) == 0, violations=violations)

    # ── Tool definition validation ────────────────────────────

    def validate_tool_definition(self, tool: ToolDefinition) -> ValidationReport:
        violations = []

        if not tool.name:
            violations.append(ValidationViolation("name", "Tool name must not be empty"))
        elif not tool.name.replace("_", "").replace("-", "").isalnum():
            violations.append(ValidationViolation(
                "name",
                f"Tool name '{tool.name}' should be alphanumeric with underscores/hyphens",
                severity="WARNING",
            ))

        if not tool.description:
            violations.append(ValidationViolation(
                "description", "Tool description must not be empty", severity="WARNING"
            ))
        elif len(tool.description) < 10:
            violations.append(ValidationViolation(
                "description",
                "Tool description is too short to be useful",
                severity="WARNING",
            ))

        schema = tool.input_schema
        if schema.type != "object":
            violations.append(ValidationViolation(
                "inputSchema.type",
                f"Root schema type must be 'object', got '{schema.type}'"
            ))

        for prop_name, prop_schema in schema.properties.items():
            if "type" not in prop_schema:
                violations.append(ValidationViolation(
                    f"inputSchema.properties.{prop_name}",
                    "Property schema must include 'type'"
                ))
            elif prop_schema["type"] not in VALID_PARAM_TYPES:
                violations.append(ValidationViolation(
                    f"inputSchema.properties.{prop_name}.type",
                    f"Invalid type '{prop_schema['type']}'. "
                    f"Valid: {sorted(VALID_PARAM_TYPES)}"
                ))

        for req_field in schema.required:
            if req_field not in schema.properties:
                violations.append(ValidationViolation(
                    "inputSchema.required",
                    f"Required field '{req_field}' not in properties"
                ))

        errors = [v for v in violations if v.severity == "ERROR"]
        return ValidationReport(passed=len(errors) == 0, violations=violations)

    # ── Tool input validation ─────────────────────────────────

    def validate_tool_input(self, tool: ToolDefinition,
                             arguments: dict) -> ValidationReport:
        """
        Validate caller-supplied arguments against the tool's input schema.
        This is what the MCP server should do before executing a tool.
        """
        violations = []
        schema = tool.input_schema

        # Required fields present
        for req in schema.required:
            if req not in arguments:
                violations.append(ValidationViolation(
                    f"arguments.{req}",
                    f"Required parameter '{req}' is missing"
                ))

        # Type checking for provided fields
        for arg_name, arg_value in arguments.items():
            if arg_name not in schema.properties:
                violations.append(ValidationViolation(
                    f"arguments.{arg_name}",
                    f"Unknown parameter '{arg_name}' not in tool schema",
                    severity="WARNING",
                ))
                continue

            expected_type = schema.properties[arg_name].get("type")
            if expected_type and not self._type_matches(arg_value, expected_type):
                violations.append(ValidationViolation(
                    f"arguments.{arg_name}",
                    f"Expected type '{expected_type}', "
                    f"got '{type(arg_value).__name__}' for value {arg_value!r}"
                ))

            # Enum validation
            if "enum" in schema.properties[arg_name]:
                allowed = schema.properties[arg_name]["enum"]
                if arg_value not in allowed:
                    violations.append(ValidationViolation(
                        f"arguments.{arg_name}",
                        f"Value {arg_value!r} not in allowed enum: {allowed}"
                    ))

        errors = [v for v in violations if v.severity == "ERROR"]
        return ValidationReport(passed=len(errors) == 0, violations=violations)

    # ── Helpers ───────────────────────────────────────────────

    @staticmethod
    def _type_matches(value: Any, expected: str) -> bool:
        mapping = {
            "string":  str,
            "number":  (int, float),
            "integer": int,
            "boolean": bool,
            "array":   list,
            "object":  dict,
        }
        expected_type = mapping.get(expected)
        if expected_type is None:
            return True   # unknown type, skip
        # bool is subclass of int — distinguish them
        if expected == "integer" and isinstance(value, bool):
            return False
        if expected == "boolean" and isinstance(value, int) and not isinstance(value, bool):
            return False
        return isinstance(value, expected_type)
