"""Read-only SPARQL client for GraphDB."""

import json
import urllib.parse
import urllib.request


class Store:
    def __init__(self, endpoint: str, timeout: float = 120.0):
        self.endpoint, self.timeout = endpoint, timeout

    def select(self, query: str) -> list[dict[str, str]]:
        request = urllib.request.Request(self.endpoint, urllib.parse.urlencode({"query": query}).encode(),
                                         {"Accept": "application/sparql-results+json"})
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            bindings = json.load(response)["results"]["bindings"]
        return [{k: v["value"] for k, v in row.items()} for row in bindings]
