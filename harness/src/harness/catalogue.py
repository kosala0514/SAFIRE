"""The nine competency queries: the values each needs, with defaults and allowed ranges."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Query:
    id: str
    question: str
    needs: tuple[str, ...]                                   # fire | site | time | detection
    defaults: dict = field(default_factory=dict)             # optional numbers
    maxima: dict = field(default_factory=dict)
    minima: dict = field(default_factory=dict)


QUERIES = {q.id: q for q in [
    Query("cq1",
          "When was wildfire incident E recorded as discovered, and when and by which satellite was the first hotspot detected within d km of it?",
          ("fire",),
          defaults={"d": 1.0},
          maxima={"d": 1.0}),
    Query("cq2",
          "What are the incident type, size and containment date of wildfire incident E, and its reported percent contained and fire behaviour where available, and its intensity as the peak fire radiative power?",
          ("fire",)),
    Query("cq3",
          "Over the t hours before T (t ≥ 24), is the activity of wildfire incident E increasing, stable or decreasing compared with the preceding t hours, judged by hotspot count and total fire radiative power for each sensor type?",
          ("fire", "time"),
          defaults={"t": 48},
          maxima={"t": 168},
          minima={"t": 24}),
    Query("cq4",
          "What temperature, relative humidity, wind speed, wind direction and precipitation were observed at the station nearest site S within r km and h hours of time T, and which station gave each value, at what distance and time?",
          ("site", "time"),
          defaults={"r": 50.0, "h": 4},
          maxima={"r": 100.0, "h": 24}),
    Query("cq5",
          "Which schools and hospitals lie inside the mapped perimeter of wildfire incident E or within r km of it?",
          ("fire",),
          defaults={"r": 10.0},
          maxima={"r": 10.0}),
    Query("cq6",
          "Which satellite hotspots were detected within r km of site S in the t hours before T, with their location, acquisition time, satellite, confidence, fire radiative power and hotspot type?",
          ("site", "time"),
          defaults={"r": 5.0, "t": 48},
          maxima={"r": 50.0, "t": 168}),
    Query("cq7",
          "Which of those hotspots fall inside, or within d km of, the mapped perimeter of a wildfire discovered on or before the hotspot's acquisition date?",
          ("site", "time"),
          defaults={"r": 5.0, "t": 48, "d": 1.0},
          maxima={"r": 50.0, "t": 168, "d": 1.0}),
    Query("cq8",
          "Which fire stations lie inside the mapped perimeter of wildfire incident E or within r km of it, ranked by straight-line distance?",
          ("fire",),
          defaults={"r": 10.0},
          maxima={"r": 10.0}),
    Query("cq9",
          "Was thermal detection D recorded during the day or at night?",
          ("detection",)),
]}
