"""Step 1, Plan (model): pick one of the nine queries and its values.

The model proposes; code keeps only values that the question actually supports.
"""

import re
from datetime import datetime, timezone

from . import catalogue
from .verify import MONTHS, _iso_dates

CANT = "I can't answer that yet."
SYSTEM = """You map a question about California wildfires to one of nine queries and copy its values.
query: the id of the matching query, or "none" if no query answers the question.
fire: the fire's name as written, with its year if given. place: a site name or coordinates as written.
detection_id: like HS0000001.
radius_km: the r radius. distance_km: the d distance. window_hours: the t hours.
Use null for anything the question does not state."""

_NULLABLE = lambda kind: {"anyOf": [{"type": kind}, {"type": "null"}]}  # noqa: E731
SCHEMA = {"type": "object", "additionalProperties": False,
          "properties": {"query": {"type": "string", "enum": [*catalogue.QUERIES, "none"]},
                         "fire": _NULLABLE("string"), "place": _NULLABLE("string"),
                         "detection_id": _NULLABLE("string"), "radius_km": _NULLABLE("number"),
                         "distance_km": _NULLABLE("number"), "window_hours": _NULLABLE("number")}}
SCHEMA["required"] = list(SCHEMA["properties"])


def _stated(number, question: str) -> bool:
    return number is not None and any(float(n) == float(number) for n in re.findall(r"\d+(?:\.\d+)?", question))


_MONTH = "|".join([*MONTHS, *(m[:3] for m in MONTHS), "sept"])
_UNREAD_DATE = re.compile(rf"\b\d{{1,2}}/\d{{1,2}}\b|\b\d{{1,2}}\s+(?:of\s+)?(?:{_MONTH})\b|\b(?:{_MONTH})\.?\s+\d", re.I)
# Clock times that would be read wrongly as 24-hour UTC.
_UNREAD_CLOCK = re.compile(r"\d\s*[ap]\.?m\b|\b(noon|midday|P[SD]T|pacific|local time)\b|\d:\d\d\s*[+-]\d", re.I)
_DATE = re.compile(r"(?<!\d)(?:19|20)\d\d-\d\d-\d\d(?!\d)")
_CLOCK = re.compile(r"(?<![\d:+-])(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?(?![\d:])")


def _stated_time(question: str) -> str | None:
    """The UTC time written in the question. None if it names no date, "" if it cannot be read safely.

    The model is not asked: it can shift a date, for example by taking off the hours of "the last 48 hours".
    """
    text = _iso_dates(re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", question))
    dates = set(_DATE.findall(text))
    rest = _DATE.sub(" ", text)
    if not dates:
        return "" if _UNREAD_DATE.search(rest) else None
    rest = re.sub(r"(?<=\s)T(?=\d)|(?<=\d)(Z|[+]00:00)\b|\bUTC\b", " ", rest)
    clocks = set(_CLOCK.findall(rest))
    if len(dates) > 1 or len(clocks) > 1 or _UNREAD_CLOCK.search(rest) or _UNREAD_DATE.search(rest):
        return ""
    clock = clocks.pop() if clocks else "00:00"
    try:
        return datetime.fromisoformat(f"{dates.pop()}T{clock.zfill(5 if clock.count(':') == 1 else 8)}+00:00").isoformat()
    except ValueError:
        return ""


def _written(question: str, unit: str) -> float | None:
    """The number written before a unit, if the question holds exactly one such value."""
    found = {float(n) for n in re.findall(rf"(?<![\d.:])(\d+(?:\.\d+)?)[\s-]*(?:{unit})\b", question, re.I)}
    return found.pop() if len(found) == 1 else None


def _coordinates(question: str) -> tuple[float, float] | None:
    found = re.search(r"(-?\d{1,2}\.\d+)\s*,\s*(-?\d{1,3}\.\d+)", question)
    return (float(found[1]), float(found[2])) if found else None


def plan(model, question: str) -> dict:
    """Returns {"query", "values", "fire_text", "defaults_used"} or {"status", "reply"}."""
    listing = "\n".join(f"{q.id}: {q.question}" for q in catalogue.QUERIES.values())
    raw = model.complete(SYSTEM, f"Queries:\n{listing}\n\nQuestion: {question}", SCHEMA)
    query = catalogue.QUERIES.get(raw.get("query"))
    if not query:
        return {"status": "unsupported", "reply": CANT}

    values, used, ask = {}, [], []
    fire_text = None
    for need in query.needs:
        if need == "fire":
            fire_text = (raw.get("fire") or "").strip()
            years = set(re.findall(r"\b(?:19|20)\d\d\b", question))
            if fire_text and len(years) == 1 and not re.search(r"\b(19|20)\d\d\b", fire_text):
                fire_text = f"{fire_text} {years.pop()}"
            if not fire_text:
                ask.append("which fire")
        elif need == "site":
            point = _coordinates(question)
            if not point:
                named = re.search(r"\bsite\s+([A-Za-z0-9]+)\b", question, re.I)
                from .config import SITES
                point = SITES.get(named[1].lower()) if named else None
            if point:
                values["site"] = list(point)
            else:
                ask.append("which place (a known site, or latitude, longitude)")
        elif need == "time":
            stated = _stated_time(question)
            if stated:
                values["time"] = stated
            elif stated is None and re.search(r"\b(now|latest|current|currently|today|the last|past)\b", question, re.I):
                values["time"] = "latest"
            else:
                ask.append("one date and time in UTC (like 2026-07-16 14:00)")
        elif need == "detection":
            found = re.search(r"\bHS\d+\b", question, re.I)
            if found:
                values["detection"] = found[0].upper()
            else:
                ask.append("which detection (an id like HS0000001)")

    names = {"r": "radius_km", "d": "distance_km", "t": "window_hours"}
    distances = [n for n in query.defaults if n in ("r", "d")]
    for name, default in query.defaults.items():
        # Code reads the value where the unit can only mean one thing; otherwise the model's is checked.
        written = None
        if name in ("t", "h"):
            written = _written(question, "hours?|hrs?|h")
        elif len(distances) == 1:
            written = _written(question, "km|kilomet(?:re|er)s?")
        given = written if written is not None else raw.get(names.get(name))
        if written is not None or _stated(given, question):
            low = query.minima.get(name)
            if not 0 < given <= query.maxima[name] or (low and given < low):
                bottom = f"at least {low:g}" if low else "above 0"
                return {"status": "unclear",
                        "reply": f"{name} must be {bottom} and at most {query.maxima[name]:g}. Please ask again."}
            values[name] = given
        else:
            values[name] = default
            used.append(f"{name} = {default:g}{' h' if name in ('t', 'h') else ' km'}")
    if ask:
        return {"status": "unclear", "reply": f"Please tell me {' and '.join(ask)}."}
    return {"query": query.id, "values": values, "fire_text": fire_text, "defaults_used": used}
