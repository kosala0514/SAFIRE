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
    perimeter_only: bool = False                             # refused for a fire without a perimeter


QUERIES = {q.id: q for q in [
    Query("cq1",
          "When was a fire first detected, and which source detected it first?",
          ("fire",),
          defaults={"d": 1.0},
          maxima={"d": 1.0},
          perimeter_only=True),
    Query("cq2",
          "What are the type, intensity and containment status of a fire?",
          ("fire",)),
    Query("cq3",
          "Is the activity of a fire increasing, stable or decreasing over the last t hours?",
          ("fire", "time"),
          defaults={"t": 48},
          maxima={"t": 168},
          minima={"t": 24},
          perimeter_only=True),
    Query("cq4",
          "What temperature, humidity, wind and precipitation were observed at a site at a time?",
          ("site", "time")),
    Query("cq5",
          "Which schools and hospitals are inside the perimeter of a fire or within r km?",
          ("fire",),
          defaults={"r": 10.0},
          maxima={"r": 10.0},
          perimeter_only=True),
    Query("cq6",
          "Which satellite hotspots were detected within r km of a site in the last t hours?",
          ("site", "time"),
          defaults={"r": 5.0, "t": 48},
          maxima={"r": 50.0, "t": 168}),
    Query("cq7",
          "Which hotspots near a site fall inside or within d km of a wildfire perimeter?",
          ("site", "time"),
          defaults={"r": 5.0, "t": 48, "d": 1.0},
          maxima={"r": 50.0, "t": 168, "d": 1.0}),
    Query("cq8",
          "Which fire stations are inside the perimeter of a fire or within r km, nearest first?",
          ("fire",),
          defaults={"r": 10.0},
          maxima={"r": 10.0},
          perimeter_only=True),
    Query("cq9",
          "Was a thermal detection (hotspot id such as HS0000001) recorded by day or night?",
          ("detection",)),
]}
