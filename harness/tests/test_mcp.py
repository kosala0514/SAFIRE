"""The nine queries through the MCP project's servers. Skipped without that project or GraphDB.

Row counts are checked against the harness's own tools, not against hand-checked answers.
"""

import pytest

from harness import config
from harness.execute import execute
from harness.mcp_tools import McpTools, stdio
from harness.store import Store

try:
    Store(config.ENDPOINT, timeout=5).select("SELECT * WHERE { ?s ?p ?o } LIMIT 1")
    READY = (config.MCP_DIR / ".venv" / "bin" / "python").exists()
except OSError:
    READY = False
pytestmark = pytest.mark.skipif(not READY, reason="GraphDB or the MCP project is not available")

T, SITE = "2026-07-16T00:00:00+00:00", [39.72982, -120.12423]


@pytest.fixture(scope="module")
def tools():
    return McpTools({name: stdio(name) for name in ("knowledge", "compute")})


def run(tools, query, values, fire):
    return execute(tools, {"query": query, "values": values, "fire_text": fire, "defaults_used": []})


@pytest.mark.parametrize("query, fire, values, rows", [
    ("cq1", True, {"d": 1.0}, 1), ("cq2", True, {}, 1), ("cq3", True, {"time": T, "t": 48}, 2),
    ("cq4", False, {"site": SITE, "time": T}, 5), ("cq5", True, {"r": 10.0}, 6),
    ("cq6", False, {"site": SITE, "time": T, "r": 5.0, "t": 48}, 5),
    ("cq7", False, {"site": SITE, "time": T, "r": 5.0, "t": 48, "d": 1.0}, 5), ("cq8", True, {"r": 10.0}, 3),
    ("cq9", False, {"detection": "HS0000001"}, 1),
])
def test_query(tools, query, fire, values, rows):
    result = run(tools, query, values, "Elephant 2026" if fire else None)
    assert "status" not in result, result
    assert len(result["evidence"]) == rows and not [g for g in result["gaps"] if "failed" in g]
    assert all(e["record_id"] for e in result["evidence"])


@pytest.mark.parametrize("text", ["Elephant 2026", "the Elephant fire", "ELEPHANT Fire 2026"])
def test_fire_names(tools, text):
    assert [m["name"].upper() for m in tools.call("resolve_entities", text=text)] == ["ELEPHANT"]


def test_latest_time(tools):
    result = run(tools, "cq6", {"site": SITE, "time": "latest", "r": 5.0, "t": 48}, None)
    assert result["shown"]["time"].startswith("20")


def test_errors_keep_code_and_retry(tools):
    from harness.tools import ToolError

    with pytest.raises(ToolError) as error:
        tools.call("run_competency_query", query_id="cq99", values={})
    assert error.value.code == "unknown_query" and not error.value.retry
