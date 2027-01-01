"""Code checks with a fake model and fake MCP replies. They are not the expected answers of the plan."""

import pytest

from harness.execute import _data_time
from harness.flow import build_flow
from harness.llm import ModelDown
from harness.plan import _stated_time
from harness.tools import ToolError, Tools
from harness.verify import verify

FIRE = "http://purl.org/ffonto/data/fire/A-1"


class FakeTools(Tools):
    """Stands in for the MCP servers: `_send` returns what they would reply."""

    def __init__(self, rows=(), perimeter=True, down=False):
        super().__init__({})
        self.rows, self.perimeter, self.down = list(rows), perimeter, down

    def _send(self, tool, arguments):
        if self.down:
            raise ToolError(tool, "graphdb_unreachable", "Cannot reach GraphDB", True)
        if tool == "resolve_entities":
            fire = {"id": FIRE, "name": "ELEPHANT", "county": "Plumas", "discovered": "2026-07-11T00:00:00Z"}
            old = {"id": FIRE[:-1] + "2", "name": "ELEPHANT", "county": None, "discovered": "2014-01-01T00:00:00Z"}
            return {"matches": [fire, old]}
        limits = ["Straight-line distance."] + ([] if self.perimeter else ["No mapped perimeter."])
        return {"rows": self.rows, "limits": limits, "data_snapshot": "test:1",
                "latest_detection": "2026-07-31T00:00:00Z"}


class FakeModel:
    name = "fake"

    def __init__(self, *replies):
        self.replies = list(replies)

    def complete(self, system, user, schema):
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def planned(query="cq8", **values):
    return {"query": query, "fire": "Elephant", "place": None, "time": None, "detection_id": None,
            "radius_km": None, "distance_km": None, "window_hours": None, **values}


def said(text, *cites):
    return {"sentences": [{"text": text, "cites": list(cites)}]}


STATION = [{"name": "STATION ONE", "distanceKm": "2.5"}]


def run(question, tools, *replies):
    model = FakeModel(*replies)
    return build_flow(model, tools).invoke({"question": question}), model, tools


Q = "Which fire stations are near the Elephant fire of 2026?"


def test_answer_has_citation_defaults_limits_and_snapshot():
    state, _, tools = run(Q, FakeTools(STATION), planned(), said("STATION ONE is 2.5 km away.", "E1"))
    assert state["status"] == "answered" and state["wording"] == "model"
    for text in ("[E1]", "r = 10 km", "Straight-line distance", "snapshot", "Plumas, 2026"):
        assert text in state["answer"]
    assert [c["tool"] for c in tools.calls] == ["resolve_entities", "run_competency_query"]


def test_one_rewrite_then_evidence_only():
    state, model, _ = run(Q, FakeTools(STATION), planned(), said("It is 9 km away.", "E1"),
                          said("STATION TWO is near.", "E1"))
    assert state["wording"] == "evidence_only" and "distanceKm: 2.5" in state["answer"] and not model.replies


def test_model_down_at_write_returns_evidence():
    state = run(Q, FakeTools(STATION), planned(), ModelDown("off"))[0]
    assert state["status"] == "answered" and "name: STATION ONE" in state["answer"]


def test_empty_result_is_an_answer():
    state = run(Q, FakeTools([]), planned())[0]
    assert state["status"] == "answered" and "No matching records" in state["answer"]


@pytest.mark.parametrize("question, reply, tools, status, text", [
    ("Which fire stations are near the Elephant fire?", planned(), FakeTools(), "unclear", "2014"),
    ("Who won?", planned("none"), FakeTools(), "unsupported", "can't answer"),
    (Q, planned(), FakeTools(down=True), "failed", "Cannot reach GraphDB"),
    ("Was it day or night?", planned("cq9"), FakeTools(), "unclear", "detection"),
])
def test_exits(question, reply, tools, status, text):
    state = run(question, tools, reply)[0]
    assert state["status"] == status and text in state["answer"]


def test_verifier_checks_times_names_and_trends():
    evidence = [{"id": "E1", "fields": {"name": "Mercy", "time": "2026-07-16T10:00:00Z", "countTrend": "stable"}},
                {"id": "E2", "fields": {"name": "Plumas District"}}]
    assert not verify([{"text": "Mercy was stable on 16 July 2026.", "cites": ["E1"]}], evidence, {})
    for wrong in ("Mercy on 2026-07-17.", "Plumas District is near.", "Activity is increasing."):
        assert verify([{"text": wrong, "cites": ["E1"]}], evidence, {}), wrong


def test_verifier_rejects_false_absence_and_unstated_values():
    evidence = [{"id": "E1", "fields": {"variable": "temperature (C)", "value": "28.0"}}]
    assert not verify([{"text": "The temperature was 28.0 C (E1).", "cites": ["E1"]}], evidence, {})
    for wrong in ("The temperature was not observed.", "A temperature was recorded."):
        assert verify([{"text": wrong, "cites": ["E1"]}], evidence, {}), wrong


def test_a_given_date_is_not_replaced_by_latest():
    from harness.plan import plan

    question = "Over the last 48 hours before 2026-07-16T00:00:00Z, is the Elephant fire of 2026 increasing?"
    result = plan(FakeModel(planned("cq3", time="2026-07-16T00:00:00Z", window_hours=48)), question)
    assert result["values"]["time"] == "2026-07-16T00:00:00+00:00"


def test_verifier_rejects_altered_names_and_false_intensity():
    evidence = [{"id": "E1", "fields": {"name": "Loyalton Fire Department", "behaviour": "minimal"}}]
    assert not verify([{"text": "Loyalton Fire Department is near.", "cites": ["E1"]}], evidence, {})
    for wrong in ("The Loyalty fire station is near.", "Loyalton Fire Department: intensity is minimal."):
        assert verify([{"text": wrong, "cites": ["E1"]}], evidence, {}), wrong


def test_worded_answer_shows_values_once():
    answer = run(Q, FakeTools(STATION), planned(), said("STATION ONE is 2.5 km away.", "E1"))[0]["answer"]
    assert answer.count("distanceKm: 2.5") == 1 and answer.count("name: STATION ONE") == 1
    fallback = run(Q, FakeTools(STATION), planned(), ModelDown("off"))[0]["answer"]
    assert fallback.count("distanceKm: 2.5") == 1


def test_data_time_comes_from_the_records_used():
    answer = run(Q, FakeTools(STATION), planned(), ModelDown("off"))[0]["answer"]
    assert "the records used carry no time" in answer and "2026-07-31" not in answer
    weather = [{"variable": "temperature (C)", "value": "28", "observedAt": "2026-07-15T23:00:00Z"},
               {"variable": "wind speed (m/s)", "value": "3", "observedAt": "2026-07-16T00:10:00Z"}]
    answer = run("Weather at site s on 2026-07-16T00:00:00Z?", FakeTools(weather),
                 planned("cq4", time="2026-07-16T00:00:00Z"), ModelDown("off"))[0]["answer"]
    assert "records used are dated 2026-07-15T23:00:00Z to 2026-07-16T00:10:00Z" in answer


def test_data_time_of_a_trend_is_the_counted_window():
    values = {"time": "2026-07-16T00:00:00+00:00", "t": 48}
    assert _data_time("cq3", [{}], values) == "detections counted from 2026-07-12T00:00:00Z to 2026-07-16T00:00:00Z"
    assert _data_time("cq6", [], values) == "no records used"


@pytest.mark.parametrize("question, expected", [
    ("Hotspots in the last 48 hours before 2026-07-16?", "2026-07-16T00:00:00+00:00"),
    ("Hotspots in the past 48 hours before 2026-07-16T14:30:00Z?", "2026-07-16T14:30:00+00:00"),
    ("Weather at 14:00 UTC on 16th July 2026?", "2026-07-16T14:00:00+00:00"),
    ("Weather on July 16, 2026 at 9:05?", "2026-07-16T09:05:00+00:00"),
    ("Weather on 2026-07-16 14:00:30+00:00?", "2026-07-16T14:00:30+00:00"),
    ("Hotspots in the last 48 hours?", None),
    ("Is the Elephant fire of 2026 growing?", None),
    ("Hotspots in the last 48 hours before 16 July?", ""),
    ("Hotspots in the last 48 hours before 16/07/2026?", ""),
    ("Hotspots between 2026-07-12 and 2026-07-16?", ""),
    ("Weather on 2026-07-16 at 2 pm?", ""),
    ("Weather on 2026-07-16 at 14:00 PDT?", ""),
    ("Weather on 2026-07-16T14:00:00-07:00?", ""),
    ("Weather on 2026-02-30?", ""),
])
def test_time_is_read_from_the_question(question, expected):
    assert _stated_time(question) == expected


def test_the_models_time_is_ignored():
    from harness.plan import plan

    question = "Which hotspots were within 5 km of site s in the last 48 hours before 2026-07-16?"
    result = plan(FakeModel(planned("cq6", time="2026-07-14T00:00:00Z")), question)
    assert result["values"]["time"] == "2026-07-16T00:00:00+00:00"


def test_replies_are_translated():
    row = {"place": "p1", "name": "STATION ONE", "distanceKm": 2.5, "inside": False, "city": None}
    result = FakeTools([row]).call("run_competency_query", query_id="cq8", values={"fire": FIRE, "r": 10.0})
    assert result["rows"] == [{"place": "p1", "name": "STATION ONE", "distanceKm": "2.5", "inside": "false"}]
    assert result["record_ids"] == ["p1"] and result["snapshot"] == "test:1"


def test_a_year_picks_one_of_two_fires_with_the_same_name():
    assert len(FakeTools().call("resolve_entities", text="Elephant")) == 2
    assert [m["year"] for m in FakeTools().call("resolve_entities", text="the Elephant fire 2026")] == ["2026"]


@pytest.mark.parametrize("query, question, expected", [
    ("cq4", "Weather at site s within 20 km and 2 hours of 2026-07-16 14:00 UTC?", {"r": 20, "h": 2}),
    ("cq4", "Weather at site s on 2026-07-16 14:00 UTC?", {"r": 50, "h": 4}),
    ("cq1", "First hotspot within 0.5 km of the Elephant fire?", {"d": 0.5}),
    ("cq3", "Is the Elephant fire growing over the 72 hours before 2026-07-16?", {"t": 72}),
])
def test_written_values_are_used_even_if_the_model_misses_them(query, question, expected):
    from harness.plan import plan

    values = plan(FakeModel(planned(query)), question)["values"]
    assert {name: values[name] for name in expected} == expected


def test_records_that_read_the_same_are_both_kept():
    from harness.write import write

    evidence = [{"id": "E1", "fields": {}}, {"id": "E2", "fields": {}}]
    reply = {"sentences": [*said("Inside.", "E1")["sentences"], *said("Inside.", "E2")["sentences"],
                           *said("Inside.", "E2")["sentences"]]}
    assert [s["cites"] for s in write(FakeModel(reply), "?", {}, evidence)] == [["E1"], ["E2"]]


def test_a_fire_without_a_perimeter_is_answered_from_its_incident_point():
    row = {"name": "ELEPHANT", "discovered": "2026-07-01T17:50:00Z", "radiusKm": 5.0, "distanceKm": 2.958}
    wrong, right = "ELEPHANT: first hotspot within 1 km.", "ELEPHANT: first hotspot within 5.0 km."
    state = run("First hotspot within 1 km of the Elephant fire of 2026?", FakeTools([row], perimeter=False),
                planned("cq1"), said(wrong, "E1"), said(right, "E1"))[0]
    assert state["status"] == "answered" and state["wording"] == "model" and state["failures"] == 1
    assert state["answer"].startswith("This fire has no mapped perimeter")
    assert "d = 1" not in state["answer"] and "radius = 5.0 km" in state["answer"]


def test_one_record_needs_its_name_only_once():
    evidence = [{"id": "E1", "fields": {"name": "LAC-228723", "satellite": "NOAA-20"}}]
    named = {"text": "LAC-228723 was recorded.", "cites": ["E1"]}
    unnamed = {"text": "NOAA-20 detected it first.", "cites": ["E1"]}
    assert not verify([named, unnamed], evidence, {})
    assert verify([unnamed], evidence, {})
