"""Code checks with a fake model and fake data. They are not the expected answers of the plan."""

import urllib.error

import pytest

from harness import catalogue, compute, guard
from harness.execute import _data_time
from harness.flow import build_flow
from harness.knowledge import Knowledge
from harness.llm import ModelDown
from harness.plan import _stated_time
from harness.servers import compute_server, knowledge_server
from harness.tools import Tools
from harness.verify import verify

FIRE = "http://purl.org/ffonto/data/fire/A-1"


class FakeStore:
    def __init__(self, rows=(), perimeter=True, down=False):
        self.rows, self.perimeter, self.down = list(rows), perimeter, down

    def select(self, query):
        if self.down:
            raise urllib.error.URLError("refused")
        if "ffonto:FireIncident ; rdfs:label" in query:
            fire = {"iri": FIRE, "name": "ELEPHANT", "county": "Plumas", "discovered": "2026-07-11T00:00:00Z"}
            old = {"iri": FIRE[:-1] + "2", "name": "ELEPHANT", "discovered": "2014-01-01T00:00:00Z"}
            return [{**fire, **({"perimeter": "p"} if self.perimeter else {})}, old]
        if "GRAPH ?g" in query:
            return [{"g": "g", "n": "1"}]
        if "MAX(?t)" in query:
            return [{"latest": "2026-07-31T00:00:00Z"}]
        return self.rows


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


def run(question, store, *replies):
    tools = Tools({"knowledge": knowledge_server(Knowledge(store)), "compute": compute_server()})
    model = FakeModel(*replies)
    return build_flow(model, tools).invoke({"question": question}), model, tools


Q = "Which fire stations are near the Elephant fire of 2026?"


def test_answer_has_citation_defaults_limits_and_snapshot():
    state, _, tools = run(Q, FakeStore(STATION), planned(), said("STATION ONE is 2.5 km away.", "E1"))
    assert state["status"] == "answered" and state["wording"] == "model"
    for text in ("[E1]", "r = 10 km", "Distances are straight-line", "snapshot", "Plumas, 2026"):
        assert text in state["answer"]
    assert [c["tool"] for c in tools.calls] == ["resolve_entities", "run_competency_query"]


def test_one_rewrite_then_evidence_only():
    state, model, _ = run(Q, FakeStore(STATION), planned(), said("It is 9 km away.", "E1"),
                          said("STATION TWO is near.", "E1"))
    assert state["wording"] == "evidence_only" and "distanceKm: 2.5" in state["answer"] and not model.replies


def test_model_down_at_write_returns_evidence():
    state = run(Q, FakeStore(STATION), planned(), ModelDown("off"))[0]
    assert state["status"] == "answered" and "name: STATION ONE" in state["answer"]


def test_empty_result_is_an_answer():
    state = run(Q, FakeStore([]), planned())[0]
    assert state["status"] == "answered" and "No matching records" in state["answer"]


@pytest.mark.parametrize("question, reply, store, status, text", [
    ("Which fire stations are near the Elephant fire?", planned(), FakeStore(), "unclear", "2014"),
    ("Who won?", planned("none"), FakeStore(), "unsupported", "can't answer"),
    (Q, planned(), FakeStore(perimeter=False), "unsupported", "no mapped perimeter"),
    (Q, planned(), FakeStore(down=True), "failed", "Cannot reach GraphDB"),
    ("Was it day or night?", planned("cq9"), FakeStore(), "unclear", "detection"),
])
def test_exits(question, reply, store, status, text):
    state = run(question, store, reply)[0]
    assert state["status"] == status and text in state["answer"]


def test_trend_needs_enough_detections():
    row = {"sensor": "VIIRS", "prevCount": "1", "lastCount": "1", "prevFRP": "1", "lastFRP": "9"}
    assert compute.detect_trend([row], "T", 48)["sensors"][0]["countTrend"] == "not enough data"
    row.update(prevCount="10", lastCount="20")
    assert compute.detect_trend([row], "T", 48)["sensors"][0]["countTrend"] == "increasing"


def test_distance_is_in_km():
    result = compute.measure_distance({"lat": 39.0, "lon": -120.0}, [{"id": "a", "lat": 39.01, "lon": -120.0}])
    assert result["distances"][0]["distance_km"] == pytest.approx(1.11, abs=0.01)


def test_verifier_checks_times_names_and_trends():
    evidence = [{"id": "E1", "fields": {"name": "Mercy", "time": "2026-07-16T10:00:00Z", "countTrend": "stable"}},
                {"id": "E2", "fields": {"name": "Plumas District"}}]
    assert not verify([{"text": "Mercy was stable on 16 July 2026.", "cites": ["E1"]}], evidence, {})
    for wrong in ("Mercy on 2026-07-17.", "Plumas District is near.", "Activity is increasing."):
        assert verify([{"text": wrong, "cites": ["E1"]}], evidence, {}), wrong


def test_guard_and_value_validation():
    terms = guard.ontology_terms()
    with pytest.raises(ValueError):
        guard.check("DELETE WHERE { ?s ?p ?o }", terms)
    with pytest.raises(ValueError):
        guard.check("PREFIX f: <http://purl.org/ffonto#>\nSELECT * WHERE { ?s a f:Nonsense }", terms)
    with pytest.raises(ValueError):
        Knowledge(FakeStore()).run_competency_query("cq2", {"fire": "urn:x> } #"})


def test_all_nine_bind_and_pass_the_guard():
    fire, spot = FIRE, "http://purl.org/ffonto/data/hotspot/HS1"
    given = {"fire": fire, "site": [38.0, -121.0], "time": "2026-07-20T00:00:00Z", "detection": spot}
    for query in catalogue.QUERIES.values():
        values = {n: given[n] for n in query.needs} | query.defaults
        sparql = Knowledge(FakeStore()).run_competency_query(query.id, values)["sparql"]
        for leftover in ("6AD80DE9", "39.72982", "HS0000001", "2026-07-16"):
            assert leftover not in sparql, (query.id, leftover)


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
    answer = run(Q, FakeStore(STATION), planned(), said("STATION ONE is 2.5 km away.", "E1"))[0]["answer"]
    assert answer.count("distanceKm: 2.5") == 1 and answer.count("name: STATION ONE") == 1
    fallback = run(Q, FakeStore(STATION), planned(), ModelDown("off"))[0]["answer"]
    assert fallback.count("distanceKm: 2.5") == 1


def test_data_time_comes_from_the_records_used():
    answer = run(Q, FakeStore(STATION), planned(), ModelDown("off"))[0]["answer"]
    assert "the records used carry no time" in answer and "2026-07-31" not in answer
    weather = [{"variable": "temperature (C)", "value": "28", "observedAt": "2026-07-15T23:00:00Z"},
               {"variable": "wind speed (m/s)", "value": "3", "observedAt": "2026-07-16T00:10:00Z"}]
    answer = run("Weather at site s on 2026-07-16T00:00:00Z?", FakeStore(weather),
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
