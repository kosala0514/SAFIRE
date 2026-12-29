"""SPARQL guard (adapted from Wildfire-MAS): read-only, no federation, ontology terms only."""

import re

from . import config

FFONTO = "http://purl.org/ffonto#"
VOCAB = "http://purl.org/ffonto/vocab#"
_UPDATE = re.compile(r"\b(INSERT|DELETE|LOAD|CLEAR|DROP|CREATE|ADD|MOVE|COPY|WITH|SERVICE)\b", re.I)
_PREFIX = re.compile(r"(?:PREFIX|@prefix)\s+([\w-]*):\s*<([^>]*)>\s*\.?", re.I)
_STRING = re.compile(r'"(?:[^"\\\n]|\\.)*"')
_DECLARED = re.compile(r"(?m)^\s*([\w-]+):([\w.-]+)\s+(?:a|rdf:type)\s")


def ontology_terms() -> set[str]:
    terms = set()
    for path in config.ONTOLOGY.rglob("*.ttl"):
        text = path.read_text(encoding="utf-8")
        prefixes = dict(_PREFIX.findall(text))
        terms |= {prefixes[p] + local for p, local in _DECLARED.findall(text) if p in prefixes}
    return terms


def check(query: str, terms: set[str]) -> None:
    """Raise ValueError if the query is not allowed."""
    prefixes = dict(_PREFIX.findall(query))
    body = "\n".join(line for line in query.splitlines() if not line.lstrip().startswith(("#", "PREFIX")))
    body = _STRING.sub('""', body)
    if _UPDATE.search(re.sub(r"<[^>]*>", "", body)):
        raise ValueError("query is not read-only")
    used = {prefixes[p] + local for p, local in re.findall(r"(?<![\w<?])([\w-]+):([A-Za-z_][\w-]*)", body)
            if p in prefixes}
    unknown = sorted(u for u in used if u.startswith((FFONTO, VOCAB)) and u not in terms)
    if unknown:
        raise ValueError(f"terms not in the ontology: {', '.join(unknown)}")
