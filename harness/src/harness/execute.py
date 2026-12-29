"""Step 2, Execute (code): look up the fire, then call the tools in a fixed order per query."""

import re
from datetime import datetime, timedelta, timezone

from . import catalogue
from .plan import CANT
from .tools import ToolError

FFONTO = "http://purl.org/ffonto"
# Row fields that date the record itself. CQ7 also returns the fire's discovery date, which is not one.
TIME_FIELDS = {"cq1": ("discovered", "firstHotspotTime"), "cq2": ("containedAt",), "cq4": ("observedAt",),
               "cq6": ("time",), "cq7": ("time",), "cq9": ("time",)}


def _short(value: str) -> str:
    if value.startswith(FFONTO) and "/data/" not in value:
        return value.rsplit("#", 1)[-1]
    if re.fullmatch(r"-?\d+(\.\d+)?E[+-]?\d+", value):
        return f"{float(value):.10g}"
    return value


def _evidence(rows: list[dict], ids: list[str], source: str) -> list[dict]:
    return [{"id": f"E{i}", "source": source, "record_id": record_id,
             "fields": {k: _short(str(v)) for k, v in row.items() if not str(v).startswith(FFONTO + "/data/")}}
            for i, (row, record_id) in enumerate(zip(rows, ids), 1)]


def _utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    return parsed.replace(tzinfo=parsed.tzinfo or timezone.utc).astimezone(timezone.utc)


def _data_time(query_id: str, rows: list[dict], values: dict) -> str:
    """The time of the records this answer used, not of the data as a whole."""
    if not rows:
        return "no records used"
    if query_id == "cq3":  # rows are counts, so their time is the two windows that were counted
        end = _utc(values["time"])
        start = end - 2 * timedelta(hours=float(values["t"]))
        return f"detections counted from {start:%Y-%m-%dT%H:%M:%SZ} to {end:%Y-%m-%dT%H:%M:%SZ}"
    times = sorted(_utc(str(r[f])) for r in rows for f in TIME_FIELDS.get(query_id, ()) if r.get(f))
    if not times:
        return "the records used carry no time"
    first, last = (f"{t:%Y-%m-%dT%H:%M:%SZ}" for t in (times[0], times[-1]))
    return f"records used are dated {first}" + ("" if first == last else f" to {last}")


def execute(tools, planned: dict) -> dict:
    """Returns {"evidence", "gaps", "limits", ...} or {"status", "reply"}."""
    query = catalogue.QUERIES[planned["query"]]
    values, gaps, shown = dict(planned["values"]), [], {}
    if planned["fire_text"]:
        matches = tools.call("resolve_entities", text=planned["fire_text"])
        if not matches:
            return {"status": "unclear", "reply": f"I found no fire called '{planned['fire_text']}'. "
                    "What is its exact name?"}
        if len(matches) > 1:
            options = "; ".join(f"{m['name']} ({m['county']}, {m['year']})" for m in matches[:8])
            return {"status": "unclear", "reply": f"Which fire do you mean: {options}?",
                    "options": matches}
        fire = matches[0]
        values["fire"] = fire["id"]
        shown["fire"] = f"{fire['name']} ({fire['county']}, {fire['year']})"
        if query.perimeter_only and not fire["has_perimeter"]:
            return {"status": "unsupported", "reply": f"{CANT} {shown['fire']} has no mapped perimeter, and "
                    "this question cannot yet be answered from the incident point."}
    if "detection" in values:
        shown["detection"] = values["detection"]
        values["detection"] = "http://purl.org/ffonto/data/hotspot/" + values["detection"]
    if values.get("time") == "latest":
        # The latest detection in the data stands for "now", and the answer says so.
        probe = tools.call("run_competency_query", query_id="cq9",
                           values={"detection": "http://purl.org/ffonto/data/hotspot/HS0000001"})
        values["time"] = probe["latest_detection"]
        gaps.append(f"No time was given; the latest detection in the data ({values['time']}) was used.")
    for name in ("time", "r", "d", "t"):
        if name in values:
            shown[name] = str(values[name])
    if "site" in values:
        shown["site"] = f"{values['site'][0]}, {values['site'][1]}"

    result = tools.call("run_competency_query", query_id=query.id, values=values)
    rows, ids, rule = result["rows"], result["record_ids"], None

    if query.id == "cq3" and rows:
        try:
            trend = tools.call("detect_trend", detections=rows, time=values["time"], window_hours=values["t"])
            rows, rule = trend["sensors"], trend["rule"]
        except ToolError as exc:
            gaps.append(f"The trend could not be judged ({exc.code}).")
            rows = [{k: v for k, v in r.items() if not k.endswith("Trend")} for r in rows]
        ids = [values["fire"]] * len(rows)
    if query.id == "cq6" and rows:
        lat, lon = values["site"]
        try:
            measured = tools.call("measure_distance", point={"lat": lat, "lon": lon},
                                  records=[{"id": r["hotspot"], "lat": r["lat"], "lon": r["lon"]} for r in rows])
            by_id = {d["id"]: d["distance_km"] for d in measured["distances"]}
            rows = [{**r, "distanceKm": str(by_id[r["hotspot"]])} for r in rows]
        except ToolError as exc:
            gaps.append(f"Distances are approximate; measuring failed ({exc.code}).")
    if query.id == "cq2":
        gaps.append("Intensity (fire radiative power) is not returned by this query.")

    return {"evidence": _evidence(rows, ids, query.id), "gaps": gaps, "limits": result["limits"], "shown": shown,
            "rule": rule, "sparql": result["sparql"], "snapshot": result["snapshot"],
            "data_time": _data_time(query.id, rows, values)}
