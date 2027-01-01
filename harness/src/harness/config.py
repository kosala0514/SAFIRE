"""Settings. Values marked OPEN are decisions the plan has not made yet."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QUERIES = ROOT / "queries"
ONTOLOGY = ROOT / "ontology"

# "mcp" uses the servers of the MCP project; "builtin" the harness's own, kept for comparison.
TOOLS = os.getenv("HARNESS_TOOLS", "mcp")
MCP_DIR = Path(os.getenv("HARNESS_MCP_DIR", str(ROOT.parents[1] / "MCP"))).resolve()

ENDPOINT = os.getenv("HARNESS_SPARQL_ENDPOINT", "http://localhost:7200/repositories/ffonto-kg-v3")
PROVIDER = os.getenv("HARNESS_LLM", "llama")
MODEL = os.getenv("HARNESS_MODEL")
OLLAMA_HOST = os.getenv("HARNESS_OLLAMA_HOST", "http://localhost:11434")
RUN_LOG = Path(os.getenv("HARNESS_RUN_LOG", str(ROOT / "runs" / "runs.jsonl")))

MIN_DETECTIONS = int(os.getenv("HARNESS_MIN_DETECTIONS", "3"))  # OPEN: fewest detections for a trend
TREND_BAND = 0.10                                               # same band as the CQ4 query
MAX_MODEL_RECORDS = 30  # larger results are listed as evidence without model wording

# OPEN: how place text becomes a location. Coordinates in the question always work.
SITES = {"s": (39.72982, -120.12423)}  # the test site used in FFOnto-KG
