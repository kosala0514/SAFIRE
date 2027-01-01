"""MCP client for the MCP project's two servers, with a record of every call for the run log.

Replies are translated here into the shape `execute` reads.
"""

import asyncio
import os
import re
import threading
import time

from mcp.client import Client
from mcp.client.stdio import StdioServerParameters

from . import config

# Words around a fire name that are not part of it.
FILLER = r"\b(the|fire|wildfire|incident|january|february|march|april|may|june|july|august|september|" \
         r"october|november|december|in|of)\b|[(),]"
# The row field that names the record, per query. Without one, the record is the fire itself.
RECORD_FIELD = {"cq1": "hotspot", "cq3": "hotspot", "cq4": "observation", "cq5": "place", "cq6": "hotspot", "cq7": "hotspot", "cq8": "place",
                "cq9": "detection"}
SENSOR_FIELDS = {"sensor": "sensor", "previous_count": "previousCount", "last_count": "lastCount",
                 "count_trend": "countTrend", "previous_frp_mw": "previousFrpMW", "last_frp_mw": "lastFrpMW",
                 "frp_trend": "frpTrend"}


def stdio(name: str) -> StdioServerParameters:
    """How to start one server of the MCP project, with its own Python and the harness's settings."""
    python = config.MCP_DIR / ".venv" / "bin" / "python"
    if not python.exists():
        raise SystemExit(f"No MCP project at {config.MCP_DIR} (set HARNESS_MCP_DIR, and create its .venv).")
    url, _, repository = config.ENDPOINT.rstrip("/").rpartition("/repositories/")
    env = {k: v for k, v in os.environ.items()
           if k.startswith("GRAPHDB_") or k in ("HOTSPOT_RADIUS_KM", "ASSUMED_ACTIVE_DAYS")}
    env |= {"GRAPHDB_URL": url, "GRAPHDB_REPO": repository,
            "TREND_MIN_DETECTIONS": str(config.MIN_DETECTIONS)}
    return StdioServerParameters(command=str(python), args=["-m", f"{name}.server"], env=env,
                                 cwd=str(config.MCP_DIR))


def _text(value) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)


def _clean(name: str) -> str:
    name = re.sub(r"\b(19|20)\d\d\b", " ", name.casefold())
    return " ".join(re.sub(FILLER, " ", name).split())


class ToolError(RuntimeError):
    def __init__(self, tool: str, code: str, message: str, retry: bool):
        super().__init__(f"{tool}: {message}")
        self.code, self.retry = code, retry


class Tools:
    """`targets` maps server name to stdio parameters."""

    SERVER = {"resolve_entities": "knowledge", "run_competency_query": "knowledge",
              "detect_trend": "compute", "measure_distance": "compute"}

    def __init__(self, targets: dict):
        self.targets, self.calls = targets, []
        self._loop = asyncio.new_event_loop()
        threading.Thread(target=self._loop.run_forever, daemon=True).start()

    async def _call(self, server: str, tool: str, arguments: dict):
        async with Client(self.targets[server]) as client:
            return await client.call_tool(tool, arguments)

    def _raw(self, tool: str, arguments: dict):
        future = asyncio.run_coroutine_threadsafe(self._call(self.SERVER[tool], tool, arguments), self._loop)
        return future.result(timeout=300)

    def call(self, tool: str, **arguments):
        start, code = time.perf_counter(), "ok"
        try:
            return getattr(self, f"_{tool}")(**arguments)
        except ToolError as exc:
            code = exc.code
            raise
        except Exception as exc:
            code = "server_unavailable"
            raise ToolError(tool, code, repr(exc), True) from exc
        finally:
            self.calls.append({"tool": tool, "result": code, "ms": round((time.perf_counter() - start) * 1000)})

    # --- replies, translated --------------------------------------------

    def _send(self, tool: str, arguments: dict) -> dict:
        result = self._raw(tool, arguments)
        data = result.structured_content
        if result.is_error:
            if data and "code" in data:
                raise ToolError(tool, data["code"], data["message"], data["retry"])
            raise ToolError(tool, "tool_failed", result.content[0].text, False)
        return data

    def _resolve_entities(self, text: str) -> list[dict]:
        """Fires whose name equals the text. A year in the text narrows the result."""
        year = re.search(r"\b(19|20)\d\d\b", text)
        # The server matches part of a name, so send the name without the year and the words around it.
        name = re.sub(r"\b(19|20)\d\d\b|[(),]", " ", text.casefold())
        name = re.sub(r"^\s*the\b|\b(wildfire|fire|incident)\s*(of\s*)?$", " ", " ".join(name.split()))
        name = " ".join(name.split())
        if not name:
            return []
        matches = []
        for fire in self._send("resolve_entities", {"text": name})["matches"]:
            found_year = (fire.get("discovered") or "")[:4]
            if _clean(fire["name"]) != _clean(text) or (year and found_year != year.group()):
                continue
            # Only cq1 and the queries about places or activity say whether there is a perimeter.
            rows = self._send("run_competency_query",
                              {"query_id": "cq1", "values": {"fire": fire["id"]}})["rows"]
            matches.append({"id": fire["id"], "name": fire["name"], "county": fire.get("county") or "county unknown",
                            "year": found_year or "year unknown",
                            "has_perimeter": bool(rows and rows[0].get("hasPerimeter"))})
        return sorted(matches, key=lambda m: (m["year"], m["county"], m["id"]))

    def _run_competency_query(self, query_id: str, values: dict) -> dict:
        sent = {k: v for k, v in values.items() if k != "site"}
        if "site" in values:
            sent["lat"], sent["lon"] = values["site"]
        data = self._send("run_competency_query", {"query_id": query_id, "values": sent})
        rows = [{k: _text(v) for k, v in row.items() if v is not None} for row in data["rows"]]
        field = RECORD_FIELD.get(query_id)
        ids = [row.get(field) or values.get("fire", "") for row in rows]
        return {"rows": rows, "record_ids": ids, "limits": data["limits"], "snapshot": data["data_snapshot"],
                "latest_detection": data.get("latest_detection") or ""}

    def _detect_trend(self, **arguments) -> dict:
        data = self._send("detect_trend", arguments)
        return {"sensors": [{new: _text(s[old]) for old, new in SENSOR_FIELDS.items()} for s in data["sensors"]],
                "rule": data["rule"]}

    def _measure_distance(self, **arguments) -> dict:
        return self._send("measure_distance", arguments)
