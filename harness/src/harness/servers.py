"""The two read-only MCP servers. Run over stdio: python -m harness.servers knowledge|compute

Every tool returns {"ok": true, "data": ...} or {"ok": false, "error": {code, message, retry}}.
An empty result is not an error.
"""

import sys
import urllib.error
from typing import Any

from mcp.server import MCPServer

from . import compute, config
from .knowledge import Knowledge
from .store import Store


def _reply(function, *args) -> dict[str, Any]:
    try:
        return {"ok": True, "data": function(*args)}
    except urllib.error.HTTPError as exc:
        return _error("query_failed", f"GraphDB returned {exc.code}: {exc.read().decode()[:200]}", False)
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        return _error("store_unavailable", f"Cannot reach GraphDB: {exc}", True)
    except (ValueError, KeyError) as exc:
        return _error("bad_input", str(exc), False)


def _error(code: str, message: str, retry: bool) -> dict:
    return {"ok": False, "error": {"code": code, "message": message, "retry": retry}}


def knowledge_server(knowledge: Knowledge) -> MCPServer:
    server = MCPServer("knowledge", log_level="WARNING")

    @server.tool()
    def resolve_entities(text: str) -> dict[str, Any]:
        """Fire name or place text to matching IDs, or none."""
        return _reply(knowledge.resolve_entities, text)

    @server.tool()
    def run_competency_query(query_id: str, values: dict[str, Any]) -> dict[str, Any]:
        """Query ID and values to rows, record IDs, data snapshot and limits."""
        return _reply(knowledge.run_competency_query, query_id, values)

    return server


def compute_server() -> MCPServer:
    server = MCPServer("compute", log_level="WARNING")

    @server.tool()
    def detect_trend(detections: list[dict[str, Any]], time: str, window_hours: float) -> dict[str, Any]:
        """Rising, stable, falling or not enough data, with the rule used."""
        return _reply(compute.detect_trend, detections, time, window_hours)

    @server.tool()
    def measure_distance(point: dict[str, Any], records: list[dict[str, Any]]) -> dict[str, Any]:
        """Distance in km from a point to each record."""
        return _reply(compute.measure_distance, point, records)

    return server


if __name__ == "__main__":
    if sys.argv[1:] == ["knowledge"]:
        knowledge_server(Knowledge(Store(config.ENDPOINT))).run("stdio")
    elif sys.argv[1:] == ["compute"]:
        compute_server().run("stdio")
    else:
        sys.exit("usage: python -m harness.servers knowledge|compute")
