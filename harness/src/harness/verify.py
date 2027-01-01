"""Step 4, Verify (code): citations, numbers, times, names and trend words."""

import re

MONTHS = {m: i for i, m in enumerate(("january february march april may june july august september "
                                      "october november december").split(), 1)}
TREND = re.compile(r"\b(increas\w*|decreas\w*|stable|rising|falling|not enough data)\b", re.I)
TREND_SAME = {"rising": "increas", "falling": "decreas"}


def _iso_dates(text: str) -> str:
    """'16 July 2026' and 'July 16, 2026' -> '2026-07-16'."""
    def iso(day, month, year, original):
        number = MONTHS.get(month.lower())
        return f"{year}-{number:02d}-{int(day):02d}" if number else original

    text = re.sub(r"\b(\d{1,2})\s+([A-Za-z]+),?\s+((?:19|20)\d\d)\b", lambda m: iso(m[1], m[2], m[3], m[0]), text)
    return re.sub(r"\b([A-Za-z]+)\s+(\d{1,2}),?\s+((?:19|20)\d\d)\b", lambda m: iso(m[2], m[1], m[3], m[0]), text)


def _numbers(text: str) -> set[float]:
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    return {float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)}


def verify(sentences: list[dict], evidence: list[dict], asked: dict) -> list[str]:
    by_id = {e["id"]: e for e in evidence}
    names = {v for e in evidence for k, v in e["fields"].items()
             if re.search(r"name|satellite|sensor", k, re.I) and len(v) > 2}
    context = " ".join(asked.values())
    problems = [] if sentences else ["The answer is empty."]
    for s in sentences:
        cites = s.get("cites", [])
        text = re.sub(r"\[?\bE\d+\b\]?", "", _iso_dates(s.get("text", "")))  # record ids are not numbers
        if not cites or any(c not in by_id for c in cites):
            problems.append(f"Missing or unknown citation: {text!r}")
            continue
        support = " ".join([context, *(v for c in cites for v in by_id[c]["fields"].values())])
        for stamp in re.findall(r"\d{4}-\d\d-\d\d(?:T\d\d:\d\d(?::\d\d)?)?|\b\d\d:\d\d\b", text):
            if stamp not in support:
                problems.append(f"Time {stamp} is not in the cited records: {text!r}")
        missing = _numbers(text) - _numbers(support)
        if missing:
            problems.append(f"Numbers {sorted(missing)} are not in the cited records: {text!r}")
        # Dates hold small numbers, so a distance is checked against the support without them.
        undated = _numbers(re.sub(r"\d{4}-\d\d-\d\d(?:T[\d:]+)?", " ", support))
        far = {float(n) for n in re.findall(r"(\d+(?:\.\d+)?)\s*(?:km\b|kilomet)", text)} - undated
        if far:
            problems.append(f"Distances {sorted(far)} km are not in the cited records: {text!r}")
        low, low_support = text.lower(), support.lower()
        for c in cites:
            value = by_id[c]["fields"].get("value")
            if value is not None and not _numbers(value) <= _numbers(text):
                problems.append(f"The value {value} of record {c} is not stated: {text!r}")
        # A sentence about one named record must carry its name exactly as the source writes it.
        # With a single record there is nothing to confuse it with, so once in the answer is enough.
        named_elsewhere = len(evidence) == 1 and any(
            by_id[cites[0]]["fields"].get("name", "").lower() in x.get("text", "").lower() for x in sentences)
        if len(cites) == 1 and not named_elsewhere:
            name = by_id[cites[0]]["fields"].get("name")
            if name and name.lower() not in low:
                problems.append(f"The name '{name}' of record {cites[0]} is not written exactly: {text!r}")
        if "intensity" in low and not any("frp" in k.lower() for c in cites for k in by_id[c]["fields"]):
            problems.append(f"The cited records give no intensity (radiative power): {text!r}")
        if re.search(r"\b(no|not|none|never|without|unavailable)\b", low) and \
                not re.search(r"\b(no|not|none)\b", low_support):
            problems.append(f"The cited records do not say anything is missing or absent: {text!r}")
        wrong = sorted(n for n in names if re.search(rf"(?<!\w){re.escape(n.lower())}(?!\w)", low)
                       and n.lower() not in low_support)
        # A run of capitalised words is a name as the source writes it (HIFLD and WFIGS use capitals).
        wrong += [n for n in re.findall(r"\b[A-Z]{3,}(?:\s+[A-Z&.'-]{2,})+\b", text) if n.lower() not in low_support]
        if wrong:
            problems.append(f"Names {wrong} are not in the cited records: {text!r}")
        for word in TREND.findall(low):
            stem = TREND_SAME.get(word, word[:6])
            if stem not in low_support:
                problems.append(f"'{word}' is not supported by the cited records: {text!r}")
    return problems
