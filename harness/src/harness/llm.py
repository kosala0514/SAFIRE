"""Model adapter. The harness only needs `complete(system, user, schema) -> dict`.

Llama (through Ollama) is implemented. Claude and OpenAI are to be added to PROVIDERS later.
"""

import json
import urllib.request
from typing import Protocol

from . import config


class ModelDown(RuntimeError):
    """No usable reply from the model."""


class Model(Protocol):
    name: str

    def complete(self, system: str, user: str, schema: dict) -> dict: ...


class Llama:
    def __init__(self, model: str | None = None, host: str = config.OLLAMA_HOST, num_ctx: int = 16384,
                 timeout: float = 600.0):
        self.name = model or "llama3.1:8b"
        self.host, self.num_ctx, self.timeout = host.rstrip("/"), num_ctx, timeout

    def complete(self, system: str, user: str, schema: dict) -> dict:
        body = {"model": self.name, "stream": False, "format": schema,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "options": {"temperature": 0, "num_ctx": self.num_ctx, "num_predict": 4000}}
        request = urllib.request.Request(f"{self.host}/api/chat", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                reply = json.load(response)
            # Ollama silently drops the start of an over-long prompt.
            if reply.get("done_reason") == "length" or reply.get("prompt_eval_count", 0) >= self.num_ctx - 16:
                raise ModelDown("the model's input or output did not fit")
            return json.loads(reply["message"]["content"])
        except (OSError, ValueError, KeyError) as exc:
            raise ModelDown(f"{self.name}: {exc}") from exc


PROVIDERS = {"llama": Llama}


def build_model() -> Model:
    if config.PROVIDER not in PROVIDERS:
        raise SystemExit(f"HARNESS_LLM={config.PROVIDER!r} is not available yet. Available: {sorted(PROVIDERS)}")
    return PROVIDERS[config.PROVIDER](config.MODEL)
