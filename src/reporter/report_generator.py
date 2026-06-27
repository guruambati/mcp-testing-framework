"""
report_generator.py
===================
Generates JSON and console reports from MCP test runs.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.server.mock_mcp_server import MockMCPServer


class MCPReportGenerator:

    def __init__(self, server: "MockMCPServer", suite_name: str = "MCP Test Suite"):
        self._server     = server
        self._suite_name = suite_name

    def to_dict(self) -> dict:
        log = self._server.audit_log
        return {
            "suite":      self._suite_name,
            "timestamp":  datetime.now(timezone.utc).isoformat(),
            "summary": {
                "total_invocations": len(log),
                "succeeded":         sum(1 for r in log if r.succeeded),
                "failed":            sum(1 for r in log if not r.succeeded),
                "avg_duration_ms":   round(sum(r.duration_ms for r in log) / len(log), 3)
                                     if log else 0,
            },
            "invocations": [
                {
                    "id":          r.invocation_id,
                    "tool":        r.tool_name,
                    "arguments":   r.arguments,
                    "succeeded":   r.succeeded,
                    "error":       r.error,
                    "duration_ms": r.duration_ms,
                }
                for r in log
            ],
        }

    def save_json(self, path: str = "reports/mcp_report.json") -> Path:
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(self.to_dict(), indent=2))
        return output

    def print_summary(self) -> None:
        d   = self.to_dict()
        s   = d["summary"]
        log = self._server.audit_log
        print(f"\n{'='*55}")
        print(f"  {self._suite_name}")
        print(f"  Invocations : {s['total_invocations']}  "
              f"✓ {s['succeeded']}  ✗ {s['failed']}")
        print(f"  Avg latency : {s['avg_duration_ms']:.2f}ms")
        print(f"{'='*55}")
        for r in log:
            icon = "✓" if r.succeeded else "✗"
            print(f"  {icon}  [{r.tool_name:<30}] "
                  f"{r.duration_ms:.2f}ms  "
                  f"{'ERROR: ' + r.error if r.error else ''}")
        print(f"{'='*55}\n")
