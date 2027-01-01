"""MCP client for both servers, with a record of every call for the run log."""

import asyncio
import os
import sys
import threading
import time

from mcp.client import Client
from mcp.client.stdio import StdioServerParameters


class ToolError(RuntimeError):
    def __init__(self, tool: str, code: str, message: str, retry: bool):
        super().__init__(f"{tool}: {message}")
        self.code, self.retry = code, retry


def stdio(name: str) -> StdioServerParameters:
    env = {k: v for k, v in os.environ.items() if k.startswith("HARNESS_")}
    return StdioServerParameters(command=sys.executable, args=["-m", "harness.servers", name], env=env or None)


class Tools:
    """`targets` maps server name to an MCPServer (in-process) or stdio parameters."""

    SERVER = {"resolve_entities": "knowledge", "run_competency_query": "knowledge",
              "detect_trend": "compute", "measure_distance": "compute"}

    def __init__(self, targets: dict):
        self.targets, self.calls = targets, []
        self._loop = asyncio.new_event_loop()
        threading.Thread(target=self._loop.run_forever, daemon=True).start()

    async def _call(self, server: str, tool: str, arguments: dict):
        async with Client(self.targets[server]) as client:
            return await client.call_tool(tool, arguments)

    def _raw(self, tool: str, arguments: dict):
        future = asyncio.run_coroutine_threadsafe(self._call(self.SERVER[tool], tool, arguments), self._loop)
        return future.result(timeout=300)

    def _invoke(self, tool: str, arguments: dict):
        """One call to the harness's own servers, which wrap replies in {ok, data}."""
        result = self._raw(tool, arguments)
        if result.is_error:
            raise ToolError(tool, "tool_failed", result.content[0].text, False)
        reply = result.structured_content
        reply = reply["result"] if set(reply) == {"result"} else reply
        if not reply["ok"]:
            raise ToolError(tool, **reply["error"])
        return reply["data"]

    def call(self, tool: str, **arguments):
        start, code = time.perf_counter(), "ok"
        try:
            return self._invoke(tool, arguments)
        except ToolError as exc:
            code = exc.code
            raise
        except Exception as exc:
            code = "server_unavailable"
            raise ToolError(tool, code, repr(exc), True) from exc
        finally:
            self.calls.append({"tool": tool, "result": code, "ms": round((time.perf_counter() - start) * 1000)})
