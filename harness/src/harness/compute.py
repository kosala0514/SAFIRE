"""Compute tools: detect_trend and measure_distance. They work only on what is passed in."""

from pyproj import Transformer

from . import config

_ALBERS = Transformer.from_crs("EPSG:4326", "EPSG:3310", always_xy=True)  # as used for linking


def _verdict(before: float, after: float) -> str:
    if after > before * (1 + config.TREND_BAND):
        return "increasing"
    if after < before * (1 - config.TREND_BAND):
        return "decreasing"
    return "stable"


def detect_trend(detections: list[dict], time: str, window_hours: float) -> dict:
    """`detections` holds, per sensor, the counts and radiative power of the two windows (CQ4 query)."""
    results = []
    for row in detections:
        before, after = float(row["prevCount"]), float(row["lastCount"])
        enough = before + after >= config.MIN_DETECTIONS
        results.append({
            "sensor": str(row["sensor"]).rsplit("#", 1)[-1],
            "previousCount": row["prevCount"], "lastCount": row["lastCount"],
            "countTrend": _verdict(before, after) if enough else "not enough data",
            "previousFrpMW": row["prevFRP"], "lastFrpMW": row["lastFRP"],
            "frpTrend": _verdict(float(row["prevFRP"]), float(row["lastFRP"])) if enough else "not enough data",
        })
    rule = (f"Last {window_hours:g} h before {time} against the {window_hours:g} h before that, per sensor. "
            f"A change of more than {config.TREND_BAND:.0%} is increasing or decreasing. Fewer than "
            f"{config.MIN_DETECTIONS} detections over both windows is not enough data.")
    return {"sensors": results, "rule": rule}


def measure_distance(point: dict, records: list[dict]) -> dict:
    """Straight-line distance in km from the point to each record, in California Albers."""
    x0, y0 = _ALBERS.transform(float(point["lon"]), float(point["lat"]))
    distances = []
    for record in records:
        x, y = _ALBERS.transform(float(record["lon"]), float(record["lat"]))
        distances.append({"id": record["id"], "distance_km": round(((x - x0) ** 2 + (y - y0) ** 2) ** 0.5 / 1000, 3)})
    return {"distances": distances}
