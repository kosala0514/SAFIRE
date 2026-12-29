"""Knowledge tools: resolve_entities and run_competency_query."""

import hashlib
import math
import re
from datetime import datetime, timezone

from . import catalogue, guard

PREFIXES = """PREFIX ffonto: <http://purl.org/ffonto#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""
DATA = "http://purl.org/ffonto/data/"
FILLER = r"\b(the|fire|wildfire|incident|january|february|march|april|may|june|july|august|september|" \
         r"october|november|december|in|of)\b|[(),]"


def _iri(kind: str, value: str) -> str:
    if not re.fullmatch(re.escape(DATA + kind + "/") + r"[\w-]+", value):
        raise ValueError(f"not a {kind} IRI: {value!r}")
    return f"<{value}>"


def _when(value: str) -> str:
    parsed = datetime.fromisoformat(value)
    parsed = parsed.replace(tzinfo=parsed.tzinfo or timezone.utc).astimezone(timezone.utc)
    return f'"{parsed:%Y-%m-%dT%H:%M:%SZ}"^^xsd:dateTime'


class Knowledge:
    def __init__(self, store):
        self.store = store
        self.terms = guard.ontology_terms()
        self._fires: list[dict] | None = None
        self._info: dict | None = None

    # --- resolve_entities --------------------------------------------------

    def resolve_entities(self, text: str) -> list[dict]:
        """Fires whose name equals the text. A year in the text narrows the result."""
        if self._fires is None:
            self._fires = self.store.select(PREFIXES + """
SELECT ?iri ?name ?county ?discovered ?year ?perimeter WHERE {
  ?iri a ffonto:FireIncident ; rdfs:label ?name .
  OPTIONAL { ?iri ffonto:county ?county }
  OPTIONAL { ?iri ffonto:discoveredAt ?discovered }
  OPTIONAL { ?iri ffonto:fireYear ?year }
  OPTIONAL { ?iri ffonto:hasPerimeter ?perimeter }
}""")

        def clean(value: str) -> str:
            value = re.sub(r"\b(19|20)\d\d\b", " ", value.casefold())
            return " ".join(re.sub(FILLER, " ", value).split())

        year = re.search(r"\b(19|20)\d\d\b", text)
        matches = {}
        for row in self._fires:
            found_year = row.get("year") or row.get("discovered", "")[:4]
            if clean(row["name"]) == clean(text) and (not year or found_year == year.group()):
                matches[row["iri"]] = {
                    "id": row["iri"], "name": row["name"], "county": row.get("county", "county unknown"),
                    "year": found_year or "year unknown", "has_perimeter": "perimeter" in row}
        return sorted(matches.values(), key=lambda m: (m["year"], m["county"], m["id"]))

    # --- run_competency_query ------------------------------------------------

    def info(self) -> dict:
        """What identifies this copy of the data, and how recent it is."""
        if self._info is None:
            graphs = self.store.select("SELECT ?g (COUNT(*) AS ?n) WHERE { GRAPH ?g { ?s ?p ?o } } "
                                       "GROUP BY ?g ORDER BY ?g")
            digest = hashlib.sha256("".join(f"{r['g']}={r['n']};" for r in graphs).encode()).hexdigest()[:10]
            latest = self.store.select(PREFIXES + "SELECT (MAX(?t) AS ?latest) WHERE { ?h ffonto:acquiredAt ?t }")
            self._info = {"snapshot": digest, "latest_detection": latest[0].get("latest", "") if latest else ""}
        return self._info

    def _terms(self, name: str, value) -> dict[str, str]:
        """SPARQL text for one value. Nothing from the user reaches a query unvalidated."""
        if name == "fire":
            return {"{fire}": _iri("fire", value)}
        if name == "detection":
            return {"{detection}": _iri("hotspot", value)}
        if name == "time":
            return {"{time}": _when(value)}
        if name == "site":
            lat, lon = (float(v) for v in value)
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError("coordinates out of range")
            return {"{lat}": f"{lat:.5f}", "{lon}": f"{lon:.5f}"}
        raise ValueError(f"unknown value {name}")

    def run_competency_query(self, query_id: str, values: dict) -> dict:
        query = catalogue.QUERIES[query_id]
        expected = set(query.needs) | set(query.defaults)
        if set(values) != expected:
            raise ValueError(f"{query_id} needs values {sorted(expected)}")
        terms: dict[str, str] = {}
        for name in query.needs:
            terms |= self._terms(name, values[name])
        for name in query.defaults:
            number = float(values[name])
            if not (math.isfinite(number) and 0 < number <= query.maxima[name]):
                raise ValueError(f"{name} must be above 0 and at most {query.maxima[name]:g}")
            terms["{%s}" % name] = f'"PT{int(number)}H"^^xsd:dayTimeDuration' if name == "t" else f"{number:.3f}"
        text = catalogue.load(query)
        for anchor, template in query.anchors.items():
            for key, term in terms.items():
                template = template.replace(key, term)
            text = text.replace(anchor, template)
        guard.check(text, self.terms)
        rows = self.store.select(text)
        fallback = values.get("fire") or values.get("detection") or ""
        ids = [next((v for v in row.values() if v.startswith(DATA)), fallback) for row in rows]
        return {"rows": rows, "record_ids": ids, "limits": list(query.limits), "sparql": text, **self.info()}
