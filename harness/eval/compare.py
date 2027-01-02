"""Compare what the harness retrieves with the expected answers in expected_answers.json.

By default each case is given its query and values directly, so no model is used: this checks the
queries, tools and data. With --model the written question goes through the whole harness, which also
checks how it is read, and shows how each answer was worded. Needs GraphDB, the MCP project and, with
--model, Ollama.

    python eval/compare.py
    python eval/compare.py --model [--out answers.jsonl]
"""

import argparse
import json
import sys
from pathlib import Path

from harness.config import SITES
from harness.execute import execute
from harness.flow import build_flow
from harness.llm import build_model
from harness.tools import Tools, stdio

EXPECTED = Path(__file__).with_name("expected_answers.json")
SITE = list(SITES["s"])
ELEPHANT, NO_PERIMETER = "ELEPHANT 2026", "LAC-228723 2026"
AT = "2026-07-16T00:00:00+00:00"
NEAR = {"site": SITE, "time": AT, "r": 5, "t": 48}

CASES = {  # case id: (query, fire, values)
    "cq1": ("cq1", ELEPHANT, {"d": 1}),
    "cq2": ("cq2", ELEPHANT, {}),
    "cq3": ("cq3", ELEPHANT, {"time": AT, "t": 48}),
    "cq4": ("cq4", None, {"site": SITE, "time": AT, "r": 50, "h": 4}),
    "cq5": ("cq5", ELEPHANT, {"r": 10}),
    "cq6": ("cq6", None, NEAR),
    "cq7": ("cq7", None, {**NEAR, "d": 1}),
    "cq8": ("cq8", ELEPHANT, {"r": 10}),
    "cq9": ("cq9", None, {}),  # the detection id comes from the cq1 result
    "empty": ("cq6", None, {**NEAR, "time": "2026-07-05T00:00:00+00:00"}),
    "no-perimeter cq1": ("cq1", NO_PERIMETER, {"d": 1}),
    "no-perimeter cq3": ("cq3", NO_PERIMETER, {"time": "2026-07-04T00:00:00+00:00", "t": 48}),
    "no-perimeter cq5": ("cq5", NO_PERIMETER, {"r": 10}),
    "no-perimeter cq8": ("cq8", NO_PERIMETER, {"r": 10}),
}


def norm(value):
    """Numbers as numbers and text without case, so that '100.0' equals 100."""
    if value is None or isinstance(value, bool):
        return str(value).lower()
    try:
        return round(float(value), 5)
    except ValueError:
        return str(value).lower()


def pick(row: dict, **names) -> dict:
    """The row's fields under the expected answer's names."""
    return {name: norm(row.get(field)) for name, field in names.items()}


def listed(rows, **names) -> list:
    return sorted((pick(row, **names) for row in rows), key=lambda x: json.dumps(x, sort_keys=True))


def got_and_expected(case: str, query: str, rows: list[dict], expected):
    """Both sides in one comparable shape."""
    same = lambda *keys: {k: k for k in keys}  # noqa: E731
    if query == "cq1":
        row = rows[0]
        first = expected["first_hotspot"]
        got = pick(row, discovered="discovered", has_perimeter="hasPerimeter", time="firstHotspotTime",
                   satellite="satellite", distance_km="distanceKm")
        # The rows hold no hotspot position, so lat and lon are checked by cq9 for the perimeter fire only.
        want = {k: norm(v) for k, v in {"discovered": expected["discovered"],
                                        "has_perimeter": expected["has_perimeter"], "time": first["time"],
                                        "satellite": first["satellite"],
                                        "distance_km": first["distance_km"]}.items()}
        return got, want
    if query == "cq2":
        got = pick(rows[0], type="type", size_ha="sizeHa", contained_at="containedAt",
                   percent_contained="percentContained", behaviour="behaviour",
                   peak_frp_mw="peakFrpMW", peak_frp_at="peakFrpAt", peak_frp_sensor="peakFrpSensor")
        return got, {k: norm(v) for k, v in expected.items()}
    if query == "cq3":
        names = dict(previous_count="previousCount", last_count="lastCount", previous_frp_mw="previousFrpMW",
                     last_frp_mw="lastFrpMW", count_trend="countTrend", frp_trend="frpTrend")
        return ({r["sensor"]: pick(r, **names) for r in rows},
                {s: {k: norm(v) for k, v in x.items()} for s, x in expected.items()})
    if query == "cq4":
        names = dict(distance_km="stationKm", minutes_from_t="minutesFromT", station="stationName",
                     value="value", observed_at="observedAt")
        got = {r["variable"].split(" (")[0].replace(" ", "_"): pick(r, **names) for r in rows}
        return got, {k: {n: norm(v) for n, v in x.items()} for k, x in expected.items()}
    if query in ("cq5", "cq8"):
        got = listed(rows, name="name", type="type", distance_km="distanceKm")
        measured = {norm(r.get("measuredFrom")) for r in rows}
        return ((measured, got),
                ({norm(expected["measured_from"])}, listed(expected["places"], **same("name", "type", "distance_km"))))
    if query == "cq6":
        names = dict(time="time", satellite="satellite", lat="lat", lon="lon", confidence="confidence",
                     frpMW="frpMW", type="hotspotType", distance_km="distanceKm")
        return listed(rows, **names), listed(expected, **same(*names))
    if query == "cq7":
        # The rows hold no position or satellite; time, fire and distance identify each hotspot well enough.
        return (listed(rows, time="time", fire="fireName", perimeter_km="perimeterKm"),
                listed(expected, **same("time", "fire", "perimeter_km")))
    # cq9: the query returns only the time and day or night; the detection id names the rest.
    return (listed(rows, time="time", day_or_night="dayNight"),
            listed([expected], **same("time", "day_or_night")))


# Questions with no expected answer, only an expected kind of reply.
BEHAVIOUR = [
    ("unclear", "Which fire stations are within 10 km of the fire?"),
    ("unclear", "Which fire stations are near the Nosuchname fire of 2026?"),
    ("unclear", "Which satellite hotspots were detected near site S?"),
    ("unsupported", "What will the weather be in Paris next week?"),
    ("unsupported", "How many homes did the Elephant fire of 2026 destroy?"),
]


def with_model(cases: dict, out: str | None) -> int:
    model, tools = build_model(), Tools({n: stdio(n) for n in ("knowledge", "compute")})
    flow, failed, total = build_flow(model, tools), 0, 0
    runs = [(c["id"], "answered", c["question"]) for c in cases.values()]
    runs += [(f"{status} {i}", status, q) for i, (status, q) in enumerate(BEHAVIOUR, 1)]
    for case, status, question in runs:
        state = flow.invoke({"question": question})
        problems = []
        if state["status"] != status:
            problems.append(f"status {state['status']}, not {status}: {state['answer'][:300]}")
        elif status == "answered":
            query = CASES[case][0]
            if state["planned"]["query"] != query:
                problems.append(f"query {state['planned']['query']}, not {query}")
            else:
                rows = [e["fields"] for e in state["result"]["evidence"]]
                expected = cases[case]["expected"]
                try:
                    got, want = (rows, expected) if case == "empty" else got_and_expected(case, query, rows, expected)
                except Exception as exc:
                    got, want = f"error: {exc!r}", expected
                if got != want:
                    problems.append(f"expected: {want}\n      got:      {got}")
        total += 1
        failed += bool(problems)
        wording = f"  [{state['wording']}]" if state.get("wording") else ""
        print(f"{'FAIL' if problems else 'pass'}  {case}{wording}", flush=True)
        for problem in problems + [f"check: {p}" for p in state.get("problems", [])]:
            print(f"      {problem}")
        if out:
            with open(out, "a") as log:
                log.write(json.dumps({"case": case, "question": question, "model": model.name,
                                      "status": state["status"], "wording": state.get("wording"),
                                      "answer": state["answer"]}) + "\n")
    print(f"{total - failed} of {total} match ({model.name})")
    return 1 if failed else 0


def main() -> int:
    args = argparse.ArgumentParser(description="Compare the harness with the expected answers.")
    args.add_argument("--model", action="store_true", help="run the written questions through the model")
    args.add_argument("--out", help="with --model, append each answer to this file")
    args = args.parse_args()
    full = {c["id"]: c for c in json.loads(EXPECTED.read_text())["cases"]}
    assert set(full) == set(CASES), "expected_answers.json and CASES list different cases"
    if args.model:
        return with_model(full, args.out)
    cases = {i: c["expected"] for i, c in full.items()}
    tools = Tools({n: stdio(n) for n in ("knowledge", "compute")})
    failed, detection = 0, None
    for case, (query, fire, values) in CASES.items():
        if query == "cq9":
            values = {"detection": detection}
        try:
            result = execute(tools, {"query": query, "values": values, "fire_text": fire, "defaults_used": []})
            if "reply" in result:
                raise RuntimeError(result["reply"])
            rows = [e["fields"] for e in result["evidence"]]
            if case == "cq1":
                detection = rows[0]["hotspot"]
            if case == "empty":
                got, want = rows, cases[case]
            else:
                got, want = got_and_expected(case, query, rows, cases[case])
        except Exception as exc:  # one broken case must not hide the others
            got, want = f"error: {exc!r}", cases[case]
        ok = got == want
        failed += not ok
        print(f"{'pass' if ok else 'FAIL'}  {case}")
        if not ok:
            print(f"      expected: {want}\n      got:      {got}")
    print(f"{len(CASES) - failed} of {len(CASES)} match")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
