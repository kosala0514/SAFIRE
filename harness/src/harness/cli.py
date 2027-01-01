"""Command line: one question per run, with a run log."""

import argparse
import json
import time
from datetime import datetime, timezone

from . import config
from .flow import build_flow
from .llm import build_model
from .mcp_tools import McpTools
from .mcp_tools import stdio as mcp_stdio
from .tools import Tools, stdio


def log_run(state: dict, model_name: str, tools, seconds: float) -> None:
    config.RUN_LOG.parent.mkdir(parents=True, exist_ok=True)
    result = state.get("result", {})
    record = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "question": state["question"],
              "status": state.get("status"), "model": model_name, "query": state.get("planned", {}).get("query"),
              "values": result.get("shown"), "tool_calls": tools.calls, "verifier_problems": state.get("problems", []),
              "wording": state.get("wording"), "snapshot": result.get("snapshot"),
              "evidence": result.get("evidence"), "answer": state.get("answer"), "seconds": round(seconds, 1)}
    with config.RUN_LOG.open("a") as log:
        log.write(json.dumps(record) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask the harness one question.")
    parser.add_argument("question")
    args = parser.parse_args()
    model = build_model()
    if config.TOOLS not in ("mcp", "builtin"):
        raise SystemExit(f"HARNESS_TOOLS={config.TOOLS!r} is not known. Use mcp or builtin.")
    client, server = (McpTools, mcp_stdio) if config.TOOLS == "mcp" else (Tools, stdio)
    tools = client({"knowledge": server("knowledge"), "compute": server("compute")})
    start = time.perf_counter()
    state = build_flow(model, tools).invoke({"question": args.question})
    log_run(state, model.name, tools, time.perf_counter() - start)
    print(state["answer"])


if __name__ == "__main__":
    main()
