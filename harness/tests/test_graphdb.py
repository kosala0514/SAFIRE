"""The nine queries through the tools on the real repository. Skipped if GraphDB is not reachable.

Row counts are those of the FFOnto-KG queries; they are not the hand-checked expected answers.
"""

import pytest

from harness import config
from harness.execute import execute
from harness.servers import compute_server, knowledge_server
from harness.knowledge import Knowledge
from harness.store import Store
from harness.tools import Tools

try:
    Store(config.ENDPOINT, timeout=5).select("ASK { ?s ?p ?o }")
    REACHABLE = True
except KeyError:  # ASK replies have no bindings
    REACHABLE = True
except OSError:
    REACHABLE = False
pytestmark = pytest.mark.skipif(not REACHABLE, reason="GraphDB not reachable")

T, SITE = "2026-07-16T00:00:00+00:00", [39.72982, -120.12423]


@pytest.fixture(scope="module")
def tools():
    return Tools({"knowledge": knowledge_server(Knowledge(Store(config.ENDPOINT))), "compute": compute_server()})


@pytest.mark.parametrize("query, fire, values, rows", [
    ("cq1", True, {"d": 1.0}, 1), ("cq2", True, {}, 1), ("cq3", True, {"time": T, "t": 48}, 2),
    ("cq4", False, {"site": SITE, "time": T}, 5), ("cq5", True, {"r": 10.0}, 6),
    ("cq6", False, {"site": SITE, "time": T, "r": 5.0, "t": 48}, 5),
    ("cq7", False, {"site": SITE, "time": T, "r": 5.0, "t": 48, "d": 1.0}, 5), ("cq8", True, {"r": 10.0}, 3),
    ("cq9", False, {"detection": "HS0000001"}, 1),
])
def test_query(tools, query, fire, values, rows):
    planned = {"query": query, "values": values, "fire_text": "Elephant 2026" if fire else None,
               "defaults_used": []}
    result = execute(tools, planned)
    assert "status" not in result, result
    assert len(result["evidence"]) == rows
