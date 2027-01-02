"""Draft expected answers from the raw downloads only, for checking by hand.

Uses no code, query or output of the harness, the MCP project or the FFOnto-KG pipeline.
Run with a Python that has shapely and pyproj:

    python eval/draft_expected.py /path/to/FFOnto-KG/california_wildfire_2026_07
"""

import csv
import glob
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from pyproj import Transformer
from shapely.geometry import Point, shape
from shapely import transform
from shapely.ops import unary_union

RAW = Path(sys.argv[1])
OUT = Path(__file__).parent
ALBERS = Transformer.from_crs("EPSG:4326", "EPSG:3310", always_xy=True).transform

SITE = (39.72982, -120.12423)  # lat, lon of site S
T = datetime(2026, 7, 16, tzinfo=timezone.utc)
ELEPHANT, NO_PERIMETER = "ELEPHANT", "LAC-228723"
MIN_DETECTIONS, BAND, RADIUS_KM, ASSUMED_DAYS = 3, 0.10, 5.0, 3
SATELLITE = {"N": "Suomi NPP", "N20": "NOAA-20", "N21": "NOAA-21"}
HOTSPOT_TYPE = {"0": "presumed vegetation fire", "1": "active volcano",
                "2": "other static land source", "3": "offshore"}
BAD_QUALITY = {"2", "3", "6", "7"}  # suspect or erroneous

RULES = [
    "Times are UTC. Distances are straight lines in EPSG:3310; inside a perimeter counts as 0 km.",
    f"Fire without a perimeter: hotspots within {RADIUS_KM:g} km of the incident point, from the discovery date to "
    f"the out, containment or control date (else {ASSUMED_DAYS} days after), unless a perimeter fire claims them.",
    f"Trend: change above {BAND:.0%} is increasing or decreasing; under {MIN_DETECTIONS} detections in both periods "
    "together is not enough data.",
    "Schools include public and private schools.",
    f"Weather: readings with quality code {', '.join(sorted(BAD_QUALITY))} are left out. Each variable comes from the "
    "nearest station that has it, closest to the time.",
]


def when(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc) if ms else None


def iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ") if moment else None


def metres(lat, lon):
    return Point(ALBERS(lon, lat))


def features(name):
    return json.loads((RAW / name).read_text())["features"]


def irwin(value):
    return (value or "").strip("{}").upper()


# --- raw data -----------------------------------------------------------------

fires = {}
for f in features("nifc_wfigs/incidents_ca_2026-07.geojson"):
    p = f["properties"]
    end = p.get("FireOutDateTime") or p.get("ContainmentDateTime") or p.get("ControlDateTime")
    fires[irwin(p["IrwinID"])] = {
        "name": p["IncidentName"].strip(), "p": p, "discovered": when(p.get("FireDiscoveryDateTime")),
        "end": when(end), "point": metres(*f["geometry"]["coordinates"][1::-1]) if f["geometry"] else None}

perimeters = {}
for f in features("nifc_wfigs/perimeters_ca_2026-07.geojson"):
    key = irwin(f["properties"].get("poly_IRWINID") or f["properties"].get("attr_IrwinID"))
    perimeters.setdefault(key, []).append(transform(shape(f["geometry"]), lambda c: np.column_stack(ALBERS(c[:, 0], c[:, 1]))).buffer(0))
perimeters = {k: unary_union(v) for k, v in perimeters.items()}


def find(name):
    found = [k for k, v in fires.items() if v["name"].upper() == name]
    assert len(found) == 1, (name, found)
    return found[0]


hotspots, seen = [], set()
for path in sorted(glob.glob(str(RAW / "nasa_firms" / "*.csv"))):
    for row in csv.DictReader(open(path)):
        time = datetime.strptime(f"{row['acq_date']} {row['acq_time'].zfill(4)}", "%Y-%m-%d %H%M").replace(
            tzinfo=timezone.utc)
        key = (time, row["satellite"], row["latitude"], row["longitude"])
        if key in seen:
            continue
        seen.add(key)
        confidence = row["confidence"]
        if row["instrument"] == "MODIS":
            confidence = "low" if int(confidence) < 30 else "nominal" if int(confidence) < 80 else "high"
        else:
            confidence = {"l": "low", "n": "nominal", "h": "high"}[confidence]
        hotspots.append({
            "time": time, "sensor": row["instrument"], "satellite": SATELLITE.get(row["satellite"], row["satellite"]),
            "lat": float(row["latitude"]), "lon": float(row["longitude"]), "confidence": confidence,
            "frpMW": float(row["frp"]), "daynight": {"D": "day", "N": "night"}[row["daynight"]],
            "type": HOTSPOT_TYPE.get(row["type"], row["type"]),
            "xy": metres(float(row["latitude"]), float(row["longitude"]))})
hotspots.sort(key=lambda h: (h["time"], h["lat"], h["lon"]))


def shown(h, **extra):
    return {"time": iso(h["time"]), "satellite": h["satellite"], "lat": h["lat"], "lon": h["lon"], **extra}


def km(a, b):
    return round(a.distance(b) / 1000, 3)


# --- which hotspots belong to a fire ------------------------------------------

def near_perimeter(key, d):
    """Hotspots within d km of the perimeter, from the discovery date on."""
    first = fires[key]["discovered"].date()
    return [h for h in hotspots if h["time"].date() >= first and h["xy"].distance(perimeters[key]) <= d * 1000]


def active(fire, day):
    if not fire["discovered"] or not fire["point"]:
        return False
    first = fire["discovered"].date()
    last = fire["end"].date() if fire["end"] else first + timedelta(days=ASSUMED_DAYS)
    return first <= day <= last


def near_point(key):
    found = []
    for h in hotspots:
        day = h["time"].date()
        if not active(fires[key], day) or h["xy"].distance(fires[key]["point"]) > RADIUS_KM * 1000:
            continue
        if any(h["xy"].distance(g) <= 1000 for k, g in perimeters.items()
               if k in fires and fires[k]["discovered"] and fires[k]["discovered"].date() <= day):
            continue
        rivals = [(h["xy"].distance(f["point"]), k) for k, f in fires.items()
                  if k not in perimeters and active(f, day) and h["xy"].distance(f["point"]) <= RADIUS_KM * 1000]
        if min(rivals)[1] == key:
            found.append(h)
    return found


def fire_hotspots(key, d=1.0):
    return near_perimeter(key, d) if key in perimeters else near_point(key)


# --- the questions ------------------------------------------------------------

def cq1(key, d):
    fire, spots = fires[key], fire_hotspots(key, d)
    answer = {"discovered": iso(fire["discovered"]), "first_hotspot": None, "has_perimeter": key in perimeters}
    if spots:
        origin = perimeters.get(key, fire["point"])
        answer["first_hotspot"] = shown(spots[0], distance_km=km(spots[0]["xy"], origin))
    if key in perimeters:  # a check the system cannot make: anything before the discovery date
        answer["earlier_hotspots_before_discovery_date"] = sum(
            h["time"].date() < fire["discovered"].date() and h["xy"].distance(perimeters[key]) <= d * 1000
            for h in hotspots)
    return answer


def cq2(key):
    p = fires[key]["p"]
    acres = p.get("IncidentSize")
    peak = max(fire_hotspots(key), key=lambda h: h["frpMW"], default=None)
    return {"peak_frp_mw": peak and peak["frpMW"], "peak_frp_at": peak and iso(peak["time"]),
            "peak_frp_sensor": peak and peak["sensor"],
            "type": {"WF": "Wildfire", "RX": "Prescribed fire", "CX": "Incident complex"}.get(
                p.get("IncidentTypeCategory"), p.get("IncidentTypeCategory")),
            "size_ha": None if acres is None else round(acres * 0.40468564224, 3),
            "contained_at": iso(when(p.get("ContainmentDateTime"))),
            "percent_contained": p.get("PercentContained"), "behaviour": p.get("FireBehaviorGeneral")}


def cq3(key, time, hours):
    middle, start = time - timedelta(hours=hours), time - timedelta(hours=2 * hours)
    spots = [h for h in fire_hotspots(key) if start <= h["time"] < time]

    def word(before, after):
        return "increasing" if after > before * (1 + BAND) else "decreasing" if after < before * (1 - BAND) else "stable"

    answer = {}
    for sensor in ("MODIS", "VIIRS"):
        old = [h["frpMW"] for h in spots if h["sensor"] == sensor and h["time"] < middle]
        new = [h["frpMW"] for h in spots if h["sensor"] == sensor and h["time"] >= middle]
        enough = len(old) + len(new) >= MIN_DETECTIONS
        answer[sensor] = {"previous_count": len(old), "last_count": len(new),
                          "previous_frp_mw": round(sum(old), 2), "last_frp_mw": round(sum(new), 2),
                          "count_trend": word(len(old), len(new)) if enough else "not enough data",
                          "frp_trend": word(sum(old), sum(new)) if enough else "not enough data"}
    return answer


def cq4(time, r, hours):
    readings, here = {}, metres(*SITE)
    variables = ("temperature", "relative_humidity", "wind_speed", "wind_direction", "precipitation")
    for path in sorted(glob.glob(str(RAW / "noaa_ghcnh" / "psv" / "*.psv"))):
        with open(path) as handle:
            for row in csv.DictReader(handle, delimiter="|", quoting=csv.QUOTE_NONE):
                distance = None
                observed = datetime.fromisoformat(row["DATE"]).replace(tzinfo=timezone.utc)
                gap = abs((observed - time).total_seconds()) / 60
                if gap > hours * 60:
                    continue
                for name in variables:
                    if not row[name] or row[f"{name}_Quality_Code"] in BAD_QUALITY:
                        continue
                    distance = distance or km(metres(float(row["LATITUDE"]), float(row["LONGITUDE"])), here)
                    if distance <= r:
                        readings.setdefault(name, []).append((distance, gap, row["Station_name"], float(row[name]),
                                                              iso(observed)))
    return {name: None if name not in readings else dict(
        zip(("distance_km", "minutes_from_t", "station", "value", "observed_at"), min(readings[name])))
        for name in variables}


def facilities(key, r, layers):
    origin, measured = (perimeters[key], "perimeter") if key in perimeters else (fires[key]["point"], "incident point")
    found = []
    for kind, layer in layers:
        for f in features(f"hifld/{layer}_ca.geojson"):
            lon, lat = f["geometry"]["coordinates"][:2]
            distance = km(metres(lat, lon), origin)
            if distance <= r:
                found.append({"name": f["properties"]["NAME"], "type": kind, "distance_km": distance})
    return {"measured_from": measured, "places": sorted(found, key=lambda x: (x["distance_km"], x["name"]))}


def site_hotspots(time, r, hours):
    here = metres(*SITE)
    return [h for h in hotspots if time - timedelta(hours=hours) <= h["time"] <= time and h["xy"].distance(here) <= r * 1000]


def cq6(time, r, hours):
    here = metres(*SITE)
    return [shown(h, confidence=h["confidence"], frpMW=h["frpMW"], type=h["type"], distance_km=km(h["xy"], here))
            for h in site_hotspots(time, r, hours)]


def cq7(time, r, hours, d):
    found = []
    for h in site_hotspots(time, r, hours):
        for key, geometry in perimeters.items():
            fire = fires.get(key)
            if (fire and fire["p"].get("IncidentTypeCategory") == "WF" and fire["discovered"]
                    and fire["discovered"].date() <= h["time"].date() and h["xy"].distance(geometry) <= d * 1000):
                found.append(shown(h, fire=fire["name"], perimeter_km=km(h["xy"], geometry)))
    return found


def cq9(h):
    return shown(h, day_or_night=h["daynight"])


# --- cases --------------------------------------------------------------------

def main():
    e, n = find(ELEPHANT), find(NO_PERIMETER)
    schools = [("Hospital", "hospitals"), ("School", "public_schools"), ("School", "private_schools")]
    stations = [("FireStation", "fire_stations")]
    detection = near_perimeter(e, 1.0)[0]  # a named detection: the first one linked to the test fire
    name, unknown, at = f"the {ELEPHANT.title()} fire of 2026", f"the {NO_PERIMETER} fire of 2026", "2026-07-16 00:00 UTC"
    # The harness finds a detection by its id only. HS0001547 is the graph's id for this one, not in the raw files.
    described = (f"detection HS0001547 at {detection['lat']}, {detection['lon']} "
                 f"on {iso(detection['time'])}")
    cases = [
        ("cq1", f"When was {name} recorded as discovered, and when and by which satellite was the first hotspot "
                "detected within 1 km of it?", cq1(e, 1.0)),
        ("cq2", f"What are the incident type, size and containment date of {name}, and its reported percent contained "
                "and fire behaviour, and its peak fire radiative power?", cq2(e)),
        ("cq3", f"Over the 48 hours before {at}, is the activity of {name} increasing, stable or decreasing compared "
                "with the preceding 48 hours?", cq3(e, T, 48)),
        ("cq4", f"What weather was observed at the station nearest site S within 50 km and 4 hours of {at}?",
         cq4(T, 50, 4)),
        ("cq5", f"Which schools and hospitals lie inside the mapped perimeter of {name} or within 10 km of it?",
         facilities(e, 10, schools)),
        ("cq6", f"Which satellite hotspots were detected within 5 km of site S in the 48 hours before {at}?",
         cq6(T, 5, 48)),
        ("cq7", f"Which of the hotspots within 5 km of site S in the 48 hours before {at} fall inside, or within 1 km "
                "of, the mapped perimeter of a wildfire?", cq7(T, 5, 48, 1)),
        ("cq8", f"Which fire stations lie inside the mapped perimeter of {name} or within 10 km of it?",
         facilities(e, 10, stations)),
        ("cq9", f"According to the {detection['satellite']} FIRMS record, was {described} flagged as a day or night "
                "detection?", cq9(detection)),
        ("empty", "Which satellite hotspots were detected within 5 km of site S in the 48 hours before 2026-07-05 "
                  "00:00 UTC?", cq6(datetime(2026, 7, 5, tzinfo=timezone.utc), 5, 48)),
        ("no-perimeter cq1", f"When was {unknown} recorded as discovered, and when and by which satellite was the "
                             "first hotspot detected?", cq1(n, 1.0)),
        ("no-perimeter cq3", f"Over the 48 hours before 2026-07-04 00:00 UTC, is the activity of {unknown} increasing, "
                             "stable or decreasing?", cq3(n, datetime(2026, 7, 4, tzinfo=timezone.utc), 48)),
        ("no-perimeter cq5", f"Which schools and hospitals are within 10 km of {unknown}?", facilities(n, 10, schools)),
        ("no-perimeter cq8", f"Which fire stations are within 10 km of {unknown}?", facilities(n, 10, stations)),
    ]
    files = sorted(p for d in ("nasa_firms", "nifc_wfigs", "hifld", "noaa_ghcnh") for p in (RAW / d).rglob("*") if p.is_file())
    digest = hashlib.sha256(b"".join(hashlib.sha256(p.read_bytes()).digest() for p in files)).hexdigest()[:16]
    data = {"status": "draft, not checked by hand", "raw_data_digest": digest, "raw_files": len(files), "rules": RULES,
            "cases": [{"id": i, "question": q, "expected": a, "checked": False} for i, q, a in cases]}
    (OUT / "expected_answers.json").write_text(json.dumps(data, indent=1) + "\n")
    write_checklist(data)
    for i, _, answer in cases:
        print(i, json.dumps(answer)[:400])


def write_checklist(data):
    lines = ["# Expected answers (draft, to check by hand)", "",
             f"Computed from the raw downloads only ({data['raw_files']} files, digest `{data['raw_data_digest']}`).", "",
             "## Rules used (check these first)", "", *[f"- {r}" for r in data["rules"]]]

    def cell(value):
        return "; ".join(f"{k}: {cell(v)}" for k, v in value.items()) if isinstance(value, dict) else str(value)

    for case in data["cases"]:
        lines += ["", f"## {case['id']}", "", case["question"], ""]
        answer = case["expected"]
        if isinstance(answer, list):
            lines += [f"- {cell(x)}" for x in answer] or ["- Nothing found."]
        else:
            for key, value in answer.items():
                if isinstance(value, list):
                    lines += [f"- {key}: {len(value)}"] + [f"  - {cell(x)}" for x in value]
                else:
                    lines.append(f"- {key}: {cell(value)}")
        lines += ["", "- [ ] Checked"]
    (OUT / "expected_answers.md").write_text("\n".join(lines) + "\n")


main()
