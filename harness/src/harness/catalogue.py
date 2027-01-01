"""The nine competency queries: values each needs, defaults, limits and how values are bound."""

from dataclasses import dataclass, field

from . import config

# Test values written in the .rq files; binding replaces exactly this text.
FIRE = "fire:6AD80DE9-CD41-40D3-8939-A86CCF775981"
TIME = '"2026-07-16T00:00:00Z"^^xsd:dateTime'
HOURS = '"PT48H"^^xsd:dayTimeDuration'
POINT = "39.72982 -120.12423"


@dataclass(frozen=True)
class Query:
    id: str
    cq: int
    file: str
    question: str
    needs: tuple[str, ...]                                   # fire | site | time | detection
    defaults: dict = field(default_factory=dict)             # optional numbers
    maxima: dict = field(default_factory=dict)
    anchors: dict = field(default_factory=dict)              # literal text -> template
    limits: tuple[str, ...] = ()
    minima: dict = field(default_factory=dict)
    perimeter_only: bool = False                             # cannot answer for a fire without a perimeter


FACILITY_NOTE = "Facility layers are older snapshots (hospitals and public schools from 2018-19)."

QUERIES = {q.id: q for q in [
    Query("cq1", 1, "cq1_discovery_first_hotspot.rq",
          "When was a fire first detected, and which source detected it first?", ("fire",),
          {"d": 1.0}, {"d": 1.0}, {f"({FIRE} 1.0)": "({fire} {d})"}, perimeter_only=True),
    Query("cq2", 2, "cq2_type_size_containment.rq",
          "What are the type, intensity and containment status of a fire?", ("fire",),
          anchors={FIRE: "{fire}"}, limits=("Intensity is only available as fire radiative power.",)),
    Query("cq3", 4, "cq3_activity_trend.rq",
          "Is the activity of a fire increasing, stable or decreasing over the last t hours?", ("fire", "time"),
          {"t": 48}, {"t": 168}, {FIRE: "{fire}", TIME: "{time}", HOURS: "{t}"},
          ("There are only a few satellite passes a day.",), minima={"t": 24}, perimeter_only=True),
    Query("cq4", 7, "cq4_weather_at_site.rq",
          "What temperature, humidity, wind and precipitation were observed at a site at a time?",
          ("site", "time"), anchors={POINT: "{lat} {lon}", TIME: "{time}"},
          limits=("Observed station weather only, no modelled values.",)),
    Query("cq5", 11, "cq5_schools_hospitals.rq",
          "Which schools and hospitals are inside the perimeter of a fire or within r km?", ("fire",),
          {"r": 10.0}, {"r": 10.0}, {f"({FIRE} 10.0)": "({fire} {r})"},
          ("Populated places are not available.", FACILITY_NOTE), perimeter_only=True),
    Query("cq6", 16, "cq6_hotspots_near_site.rq",
          "Which satellite hotspots were detected within r km of a site in the last t hours?", ("site", "time"),
          {"r": 5.0, "t": 48}, {"r": 50.0, "t": 168},
          {POINT: "{lat} {lon}", TIME: "{time}", " 5.0)": " {r})", HOURS: "{t}"}),
    Query("cq7", 17, "cq7_hotspots_near_perimeter.rq",
          "Which hotspots near a site fall inside or within d km of a wildfire perimeter?", ("site", "time"),
          {"r": 5.0, "t": 48, "d": 1.0}, {"r": 50.0, "t": 168, "d": 1.0},
          {POINT: "{lat} {lon}", TIME: "{time}", " 5.0)": " {r})", HOURS: "{t}",
           "VALUES ?d { 1.0 }": "VALUES ?d { {d} }"}),
    Query("cq8", 19, "cq8_fire_stations.rq",
          "Which fire stations are inside the perimeter of a fire or within r km, nearest first?", ("fire",),
          {"r": 10.0}, {"r": 10.0}, {f"({FIRE} 10.0)": "({fire} {r})"},
          ("Distances are straight-line.", FACILITY_NOTE), perimeter_only=True),
    Query("cq9", 25, "cq9_day_or_night.rq",
          "Was a thermal detection (hotspot id such as HS0000001) recorded by day or night?", ("detection",), anchors={"hotspot:HS0000001": "{detection}"}),
]}


def load(query: Query) -> str:
    text = (config.QUERIES / query.file).read_text()
    missing = [a for a in query.anchors if a not in text]
    if missing:
        raise ValueError(f"{query.file} no longer contains {missing}")
    return text
